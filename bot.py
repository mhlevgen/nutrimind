#!/usr/bin/env python3
"""
NutriMind Telegram Bot - AI-powered nutrition tracking
Replaces n8n workflow functionality with complete Python implementation
"""

import os
import logging
import json
import asyncio
from datetime import datetime, date
from typing import Optional, List, Dict, Any
from io import BytesIO
import requests

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    filters, ContextTypes, ConversationHandler
)
from telegram.constants import ChatAction
from openai import OpenAI
from dotenv import load_dotenv

from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime, Float, Date, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.sql import func

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Database setup
DATABASE_URL = os.getenv('DATABASE_URL')
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Constants
DAILY_LIMIT = 3
UNLIMITED_USERS = {82422856, 1291478576, 2044989224}  # User IDs with unlimited access
SUBMIT_GOALS = 1

# Database Models
class User(Base):
    __tablename__ = "users"
    
    user_id = Column(Integer, primary_key=True, index=True)
    gender = Column(String)
    age = Column(Integer)
    height = Column(Integer)
    weight = Column(Float)
    goal = Column(Text)
    calories = Column(Integer)
    fats = Column(Integer)
    carbs = Column(Integer)
    protein = Column(Integer)
    updated = Column(DateTime, default=func.now())

class MealRaw(Base):
    __tablename__ = "meals_raw"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True)
    datetime = Column(DateTime, default=func.now())
    text = Column(Text)
    image = Column(Text)
    audio = Column(Text)
    processed = Column(Boolean, default=False)

class MealProcessed(Base):
    __tablename__ = "meals_processed"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True)
    datetime = Column(DateTime, default=func.now())
    calories = Column(Integer)
    carbs = Column(Integer)
    protein = Column(Integer)
    fats = Column(Integer)

class UsersRequestsLimits(Base):
    __tablename__ = "users_requests_limits"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True)
    date = Column(Date)
    number_of_requests = Column(Integer, default=0)

# Note: Tables already exist from n8n setup


class NutriMindBot:
    def __init__(self):
        # Initialize OpenAI client
        self.openai_client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
        
        # Get bot token
        self.bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
        if not self.bot_token:
            raise ValueError("TELEGRAM_BOT_TOKEN environment variable is required")
        
        # Supabase configuration for image storage
        self.supabase_url = os.getenv('SUPABASE_URL')
        self.supabase_key = os.getenv('SUPABASE_KEY')
        
        # Create application
        self.application = Application.builder().token(self.bot_token).build()
        
        # Add handlers
        self.setup_handlers()
    
    def setup_handlers(self):
        """Set up command and message handlers"""
        # Command handlers
        self.application.add_handler(CommandHandler("start", self.start_command))
        self.application.add_handler(CommandHandler("help", self.help_command))
        self.application.add_handler(CommandHandler("submit_your_goals", self.submit_goals_command))
        self.application.add_handler(CommandHandler("get_daily_balance", self.get_daily_balance_command))
        self.application.add_handler(CommandHandler("get_daily_recommendations", self.get_recommendations_command))
        
        # Message handlers
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_text_message))
        self.application.add_handler(MessageHandler(filters.PHOTO, self.handle_photo))
        self.application.add_handler(MessageHandler(filters.VOICE, self.handle_voice))
        
        # Callback query handler
        self.application.add_handler(CallbackQueryHandler(self.handle_callback_query))
        
        # Goals conversation handler
        self.setup_goals_conversation()
    
    def setup_goals_conversation(self):
        """Setup conversation handler for goals submission"""
        conv_handler = ConversationHandler(
            entry_points=[CommandHandler("submit_your_goals", self.submit_goals_command)],
            states={
                SUBMIT_GOALS: [MessageHandler(filters.TEXT, self.receive_goals_data)]
            },
            fallbacks=[CommandHandler("start", self.start_command)]
        )
        self.application.add_handler(conv_handler)
    
    def get_db_session(self) -> Session:
        """Get database session"""
        return SessionLocal()
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command"""
        user = update.effective_user
        welcome_message = (
            f"👋 Welcome to your AI nutrition assistant!\n\n"
            f"Start with /submit_your_goals — specify your gender, age, height, current weight and goals. "
            f"We'll calculate your daily allowance for calories, carbs, proteins and fats. "
            f"You can freely describe your goals in text in your native language — we'll understand everything!\n\n"
            f"🥗 How to submit meals:\n"
            f"Simply send a photo, text or voice message describing your food to this chat.\n"
            f"The more detailed the description, the more accurate the calculations.\n\n"
            f"📊 Commands:\n"
            f"/get_daily_balance — shows your current balance of calories, fats, carbs and proteins for today.\n\n"
            f"/get_daily_recommendations — gives recommendations for your next meal considering your balance."
        )
        await update.message.reply_text(welcome_message)
        return ConversationHandler.END
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command"""
        help_text = (
            "🤖 NutriMind - AI Nutrition Assistant\n\n"
            "Available commands:\n"
            "/start - Start the bot\n"
            "/submit_your_goals - Set up your nutrition goals\n"
            "/get_daily_balance - View today's nutrition summary\n"
            "/get_daily_recommendations - Get meal recommendations\n"
            "/help - Show this help message\n\n"
            "💬 You can also send:\n"
            "📷 Photos of your meals\n"
            "🎤 Voice descriptions\n"
            "📝 Text descriptions of what you ate"
        )
        await update.message.reply_text(help_text)
    
    async def submit_goals_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /submit_your_goals command"""
        message = (
            "Please submit your information. I will use it to provide personalized recommendations "
            "that align with your goals.\n\n"
            "Please provide the following information in a single message:\n"
            "- Gender (Male/Female)\n"
            "- Age\n"
            "- Height in cm\n"
            "- Weight in kg\n"
            "- Your goal (lose weight, maintain weight, gain weight, etc.)\n\n"
            "Example: 'Female, 28 years old, 165 cm, 60 kg, want to lose 5 kg'"
        )
        await update.message.reply_text(message)
        return SUBMIT_GOALS
    
    async def receive_goals_data(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Process goals data submission"""
        user_id = update.effective_user.id
        user_input = update.message.text
        
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, action=ChatAction.TYPING)
        
        try:
            # Use AI to parse the user input
            goals_data = await self.parse_goals_with_ai(user_input)
            
            if not goals_data:
                await update.message.reply_text(
                    "I couldn't parse your information. Please try again with the format:\n"
                    "Gender, Age, Height in cm, Weight in kg, Goal"
                )
                return SUBMIT_GOALS
            
            # Calculate nutrition targets with AI
            nutrition_targets = await self.calculate_nutrition_targets(goals_data)
            
            # Save to database
            with self.get_db_session() as db:
                user = db.query(User).filter(User.user_id == user_id).first()
                if user:
                    user.gender = goals_data['gender']
                    user.age = goals_data['age']
                    user.height = goals_data['height']
                    user.weight = goals_data['weight']
                    user.goal = goals_data['goal']
                    user.calories = nutrition_targets['calories']
                    user.fats = nutrition_targets['fats']
                    user.carbs = nutrition_targets['carbs']
                    user.protein = nutrition_targets['protein']
                    user.updated = datetime.now()
                else:
                    user = User(
                        user_id=user_id,
                        gender=goals_data['gender'],
                        age=goals_data['age'],
                        height=goals_data['height'],
                        weight=goals_data['weight'],
                        goal=goals_data['goal'],
                        calories=nutrition_targets['calories'],
                        fats=nutrition_targets['fats'],
                        carbs=nutrition_targets['carbs'],
                        protein=nutrition_targets['protein']
                    )
                    db.add(user)
                db.commit()
            
            response = (
                f"Your data was submitted!\n"
                f"Your daily allowance:\n"
                f"Calories: {nutrition_targets['calories']}\n"
                f"Carbs: {nutrition_targets['carbs']}g\n"
                f"Protein: {nutrition_targets['protein']}g\n"
                f"Fats: {nutrition_targets['fats']}g\n\n"
                f"Overall recommendations: {nutrition_targets.get('overall_recommendations', 'Follow a balanced diet aligned with your goals.')}"
            )
            
            await update.message.reply_text(response)
            return ConversationHandler.END
            
        except Exception as e:
            logger.error(f"Error processing goals: {e}")
            await update.message.reply_text(
                "Sorry, I encountered an error processing your goals. Please try again."
            )
            return ConversationHandler.END
    
    async def parse_goals_with_ai(self, user_input: str) -> Optional[Dict[str, Any]]:
        """Parse user goals input with AI"""
        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system", 
                        "content": "Extract user information from the text. Return JSON with: gender, age, height (in cm), weight (in kg), goal. Return null if information is incomplete."
                    },
                    {"role": "user", "content": user_input}
                ],
                response_format={"type": "json_object"},
                temperature=0
            )
            
            return json.loads(response.choices[0].message.content)
            
        except Exception as e:
            logger.error(f"Error parsing goals with AI: {e}")
            return None
    
    async def calculate_nutrition_targets(self, goals_data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate nutrition targets using AI"""
        prompt = {
            "role": "nutrition expert",
            "task": f"Give recommendations for daily amount of calories and nutrients (fats, carbs, and protein), so the person can achieve their goals. Return recommendations in the language of the goal message {goals_data['goal']}.",
            "input": {
                "Person": f"gender: {goals_data['gender']}, current weight, kg: {goals_data['weight']}, age: {goals_data['age']}, height, cm: {goals_data['height']}, goal: {goals_data['goal']}, current date: {datetime.now().strftime('%Y-%m-%d')}"
            },
            "required_fields": ["calories", "carbs", "protein", "fats", "overall recommendations"]
        }
        
        response = self.openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "user", "content": json.dumps(prompt)}
            ],
            response_format={"type": "json_object"},
            temperature=0
        )
        
        return json.loads(response.choices[0].message.content)
    
    async def get_daily_balance_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /get_daily_balance command"""
        user_id = update.effective_user.id
        
        with self.get_db_session() as db:
            # Get daily summary
            today = date.today()
            daily_summary = db.query(
                func.sum(MealProcessed.calories).label('calories'),
                func.sum(MealProcessed.carbs).label('carbs'),
                func.sum(MealProcessed.protein).label('protein'),
                func.sum(MealProcessed.fats).label('fats')
            ).filter(
                MealProcessed.user_id == user_id,
                func.date(MealProcessed.datetime) == today
            ).first()
            
            # Get user targets
            user = db.query(User).filter(User.user_id == user_id).first()
            
            if not user:
                await update.message.reply_text("Please set up your goals first using /submit_your_goals")
                return
            
            # Format summary
            consumed_calories = daily_summary.calories or 0
            consumed_carbs = daily_summary.carbs or 0
            consumed_protein = daily_summary.protein or 0
            consumed_fats = daily_summary.fats or 0
            
            summary_text = (
                f"Your summary for today:\n"
                f"Calories: {consumed_calories} out of {user.calories}\n"
                f"Carbs today: {consumed_carbs}g out of {user.carbs}g\n"
                f"Protein today: {consumed_protein}g out of {user.protein}g\n"
                f"Fats today: {consumed_fats}g out of {user.fats}g"
            )
            
            await update.message.reply_text(summary_text)
    
    async def get_recommendations_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /get_daily_recommendations command"""
        user_id = update.effective_user.id
        
        with self.get_db_session() as db:
            # Get daily summary and user data
            today = date.today()
            daily_summary = db.query(
                func.sum(MealProcessed.calories).label('calories'),
                func.sum(MealProcessed.carbs).label('carbs'),
                func.sum(MealProcessed.protein).label('protein'),
                func.sum(MealProcessed.fats).label('fats')
            ).filter(
                MealProcessed.user_id == user_id,
                func.date(MealProcessed.datetime) == today
            ).first()
            
            user = db.query(User).filter(User.user_id == user_id).first()
            
            if not user:
                await update.message.reply_text("Please set up your goals first using /submit_your_goals")
                return
            
            # Generate recommendations with AI
            recommendations = await self.generate_recommendations(user, daily_summary)
            
            consumed_calories = daily_summary.calories or 0
            consumed_carbs = daily_summary.carbs or 0
            consumed_protein = daily_summary.protein or 0
            consumed_fats = daily_summary.fats or 0
            
            response = (
                f"Your summary for today:\n"
                f"Calories: {consumed_calories} out of {user.calories}\n"
                f"Carbs today: {consumed_carbs}g out of {user.carbs}g\n"
                f"Protein today: {consumed_protein}g out of {user.protein}g\n"
                f"Fats today: {consumed_fats}g out of {user.fats}g\n\n"
                f"Recommendations for next meal: {recommendations['recommendations for next meal']}"
            )
            
            await update.message.reply_text(response)
    
    async def generate_recommendations(self, user: User, daily_summary) -> Dict[str, str]:
        """Generate meal recommendations with AI"""
        prompt = {
            "role": "nutrition expert",
            "task": f"Give recommendations for meals, a quick-to-cook recipe, and the amount of remaining nutrients for the rest of the day, having params of a person and their goals, and calories and nutrients they already consumed today. Return recommendations in the language of the goal message ({user.goal})",
            "input": {
                "Person": f"gender: {user.gender}, current weight, kg: {user.weight}, age: {user.age}, height, cm: {user.height}, goal: {user.goal}, calories allowance daily: {user.calories}, fats allowance daily: {user.fats}, protein allowance daily: {user.protein}, carbs allowance daily: {user.carbs}, current time: {datetime.now()}",
                "Consumed calories and nutrients for today": f"calories: {daily_summary.calories or 0}, carbs: {daily_summary.carbs or 0}, fats: {daily_summary.fats or 0}, protein: {daily_summary.protein or 0}"
            },
            "required fields": ["recommendations for next meal"]
        }
        
        response = self.openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "user", "content": json.dumps(prompt)}
            ],
            response_format={"type": "json_object"},
            temperature=0
        )
        
        return json.loads(response.choices[0].message.content)
    
    async def handle_text_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle text messages about food"""
        user_id = update.effective_user.id
        message_text = update.message.text
        
        # Check if user has reached daily limit
        if not await self.check_usage_limit(user_id):
            await update.message.reply_text(
                "Number of requests that you can submit per day on this plan is 3. Please return tomorrow!"
            )
            return
        
        # Check if message contains food information
        if not await self.is_food_related(message_text):
            await update.message.reply_text(
                "No food is detected in your text. Please submit it again describing your meal"
            )
            return
        
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, action=ChatAction.TYPING)
        
        # Store raw meal data
        with self.get_db_session() as db:
            meal_raw = MealRaw(
                user_id=user_id,
                text=message_text,
                processed=False
            )
            db.add(meal_raw)
            db.commit()
        
        # Process the meal immediately
        await self.process_submitted_meals(user_id, context)
    
    async def handle_photo(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle photo messages"""
        user_id = update.effective_user.id
        
        # Check usage limit
        if not await self.check_usage_limit(user_id):
            await update.message.reply_text(
                "Number of requests that you can submit per day on this plan is 3. Please return tomorrow!"
            )
            return
        
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, action=ChatAction.TYPING)
        
        # Get the largest photo
        photo = update.message.photo[-1]
        file = await context.bot.get_file(photo.file_id)
        
        # Download image
        image_bytes = BytesIO()
        await file.download_to_memory(image_bytes)
        image_bytes.seek(0)
        
        # Upload to storage and analyze
        try:
            # For now, we'll analyze the image directly without external storage
            # In production, you'd upload to your preferred cloud storage
            image_analysis = await self.analyze_image_with_ai(image_bytes, update.message.caption or "")
            
            if "No food is detected" in image_analysis:
                await update.message.reply_text(
                    "No food is detected on your image. Please submit image with food."
                )
                return
            
            # Ask for confirmation
            keyboard = [
                [
                    InlineKeyboardButton("Yes! Record it!", callback_data="confirm_image"),
                    InlineKeyboardButton("No! I'll submit again.", callback_data="reject_image")
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            confirmation_message = f"That's what I understood from the image: \"{image_analysis}\". Is it correct?"
            
            # Store the analysis temporarily
            context.user_data['pending_image_analysis'] = image_analysis
            context.user_data['image_caption'] = update.message.caption
            
            await update.message.reply_text(confirmation_message, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error processing image: {e}")
            await update.message.reply_text("Error processing image. Please try again.")
    
    async def handle_voice(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle voice messages"""
        user_id = update.effective_user.id
        
        # Check usage limit
        if not await self.check_usage_limit(user_id):
            await update.message.reply_text(
                "Number of requests that you can submit per day on this plan is 3. Please return tomorrow!"
            )
            return
        
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, action=ChatAction.TYPING)
        
        try:
            # Get voice file
            voice = update.message.voice
            file = await context.bot.get_file(voice.file_id)
            
            # Download voice file
            voice_bytes = BytesIO()
            await file.download_to_memory(voice_bytes)
            voice_bytes.seek(0)
            
            # Transcribe with OpenAI Whisper
            transcription = await self.transcribe_audio(voice_bytes)
            
            if not await self.is_food_related(transcription):
                await update.message.reply_text(
                    "We couldn't detect any food in your voice message, please describe your food"
                )
                return
            
            # Ask for confirmation
            keyboard = [
                [
                    InlineKeyboardButton("Yes! Record it!", callback_data="confirm_voice"),
                    InlineKeyboardButton("No! I'll submit again.", callback_data="reject_voice")
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            # Store transcription temporarily
            context.user_data['pending_voice_transcription'] = transcription
            
            confirmation_message = f"That's what I understood: \"{transcription}\". Is it correct?"
            await update.message.reply_text(confirmation_message, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error processing voice: {e}")
            await update.message.reply_text("Error processing voice message. Please try again.")
    
    async def handle_callback_query(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle callback queries from inline keyboards"""
        query = update.callback_query
        await query.answer()
        
        user_id = query.from_user.id
        data = query.data
        
        if data in ["confirm_image", "confirm_voice"]:
            # Confirmed - process the meal
            if data == "confirm_image":
                content = context.user_data.get('pending_image_analysis', '')
                caption = context.user_data.get('image_caption', '')
            else:
                content = context.user_data.get('pending_voice_transcription', '')
                caption = None
            
            # Store in database
            with self.get_db_session() as db:
                meal_raw = MealRaw(
                    user_id=user_id,
                    text=caption,
                    image=content if data == "confirm_image" else None,
                    audio=content if data == "confirm_voice" else None,
                    processed=False
                )
                db.add(meal_raw)
                db.commit()
            
            await query.edit_message_text("Message recorded! One second... we are calculating your calories")
            
            # Process the meal
            await self.process_submitted_meals(user_id, context)
            
        elif data in ["reject_image", "reject_voice"]:
            await query.edit_message_text("Message was removed! You can submit another message with voice, text or image.")
    
    async def check_usage_limit(self, user_id: int) -> bool:
        """Check if user has reached daily usage limit"""
        if user_id in UNLIMITED_USERS:
            return True
        
        today = date.today()
        
        with self.get_db_session() as db:
            # Get or create usage record
            usage_record = db.query(UsersRequestsLimits).filter(
                UsersRequestsLimits.user_id == user_id,
                UsersRequestsLimits.date == today
            ).first()
            
            if not usage_record:
                # Create new record
                usage_record = UsersRequestsLimits(
                    user_id=user_id,
                    date=today,
                    number_of_requests=0
                )
                db.add(usage_record)
                db.commit()
            
            return usage_record.number_of_requests < DAILY_LIMIT
    
    async def increment_usage(self, user_id: int):
        """Increment usage count for user"""
        today = date.today()
        
        with self.get_db_session() as db:
            usage_record = db.query(UsersRequestsLimits).filter(
                UsersRequestsLimits.user_id == user_id,
                UsersRequestsLimits.date == today
            ).first()
            
            if usage_record:
                usage_record.number_of_requests += 1
                db.commit()
    
    async def is_food_related(self, text: str) -> bool:
        """Check if text is food-related using AI"""
        try:
            prompt = {
                "role": "if else statement",
                "task": "Understand, if this text is about food and nutrition, so we will be able to calculate calories and nutrients later. Return True, if so, and False otherwise. Return in JSON format.",
                "input": text,
                "required fields": ["food"]
            }
            
            response = self.openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "user", "content": json.dumps(prompt)}
                ],
                response_format={"type": "json_object"},
                temperature=0
            )
            
            result = json.loads(response.choices[0].message.content)
            return result.get("food", False)
            
        except Exception as e:
            logger.error(f"Error checking if food-related: {e}")
            return True  # Default to allowing if check fails
    
    async def analyze_image_with_ai(self, image_bytes: BytesIO, caption: str = "") -> str:
        """Analyze image with OpenAI Vision"""
        try:
            # Convert image to base64 for API
            import base64
            image_bytes.seek(0)
            image_data = base64.b64encode(image_bytes.read()).decode('utf-8')
            
            prompt = (
                "You are a nutrition and image recognition assistant. A user may submit:\n\n"
                "1. A **photo of a meal**, optionally with a short **text description**\n"
                "2. A **photo of a food package with nutritional information**, optionally with a comment on how much they consumed\n\n"
                "If you can't see any food on the image return \"No food is detected\".\n\n"
                "Depending on what is provided, your task is as follows:\n\n"
                "### If the image is a **photo of a meal**:\n"
                "- Identify the **type of meal** (e.g., salad, burger, pasta)\n"
                "- List the **main visible ingredients** with approximate **quantities in grams**\n"
                "- Estimate the **total calories** in the portion shown\n"
                "- Estimate **macronutrients**: Fats (g), Proteins (g), Carbohydrates (g)\n\n"
                "### If the image is a **photo of a product/package**:\n"
                "- Extract all **nutritional information** visible on the label\n"
                "- If no portion info is provided, use the standard portion mentioned on the package\n\n"
                "Return it in human readable text format. Don't suggest any follow up questions."
            )
            
            if caption:
                prompt += f"\n\nUser added this information to the image: {caption}"
            
            response = self.openai_client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/jpeg;base64,{image_data}"}
                            }
                        ]
                    }
                ],
                max_tokens=500
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            logger.error(f"Error analyzing image: {e}")
            raise e
    
    async def transcribe_audio(self, audio_bytes: BytesIO) -> str:
        """Transcribe audio using OpenAI Whisper"""
        try:
            audio_bytes.seek(0)
            # Save to temporary file for OpenAI API
            import tempfile
            with tempfile.NamedTemporaryFile(suffix='.ogg', delete=False) as temp_file:
                temp_file.write(audio_bytes.read())
                temp_file.flush()
                
                with open(temp_file.name, 'rb') as audio_file:
                    response = self.openai_client.audio.transcriptions.create(
                        model="whisper-1",
                        file=audio_file
                    )
                
                os.unlink(temp_file.name)  # Clean up temp file
                return response.text
                
        except Exception as e:
            logger.error(f"Error transcribing audio: {e}")
            raise e
    
    async def process_submitted_meals(self, user_id: int, context: ContextTypes.DEFAULT_TYPE):
        """Process all unprocessed meals for a user"""
        try:
            with self.get_db_session() as db:
                # Get unprocessed meals
                unprocessed_meals = db.query(MealRaw).filter(
                    MealRaw.user_id == user_id,
                    MealRaw.processed == False
                ).all()
                
                if not unprocessed_meals:
                    return
                
                # Collect all meal information
                meal_texts = []
                for meal in unprocessed_meals:
                    if meal.text:
                        meal_texts.append(meal.text)
                    if meal.image:
                        meal_texts.append(meal.image)
                    if meal.audio:
                        meal_texts.append(meal.audio)
                
                # Analyze nutrition with AI
                nutrition_data = await self.analyze_nutrition(meal_texts)
                
                # Save processed meal
                processed_meal = MealProcessed(
                    user_id=user_id,
                    calories=nutrition_data['calories'],
                    carbs=nutrition_data['carbs'],
                    protein=nutrition_data['protein'],
                    fats=nutrition_data['fats']
                )
                db.add(processed_meal)
                
                # Mark meals as processed
                for meal in unprocessed_meals:
                    meal.processed = True
                
                db.commit()
                
                # Increment usage counter
                await self.increment_usage(user_id)
                
                # Send response to user
                response = (
                    f"Calories: {nutrition_data['calories']}\n"
                    f"Carbs: {nutrition_data['carbs']}g\n"
                    f"Protein: {nutrition_data['protein']}g\n"
                    f"Fats: {nutrition_data['fats']}g\n\n"
                    f"Explanation: {nutrition_data['explanation']}"
                )
                
                # Get chat_id from context or user_id
                try:
                    await context.bot.send_message(chat_id=user_id, text=response)
                except Exception as e:
                    logger.error(f"Error sending response to user {user_id}: {e}")
                
        except Exception as e:
            logger.error(f"Error processing meals: {e}")
            try:
                await context.bot.send_message(
                    chat_id=user_id, 
                    text="Sorry, I encountered an error processing your meal. Please try again."
                )
            except:
                pass
    
    async def analyze_nutrition(self, meal_texts: List[str]) -> Dict[str, Any]:
        """Analyze nutrition of meal texts with AI"""
        prompt = {
            "role": "nutrition expert",
            "task": "Analyze the following meal and calculate the number of calories, fats, carbs, and protein. You can get text and image input. Keep in mind that those can describe the same meal, e.g. image for a meal and text for the same meal. Some products could be different, e.g., exist in text, but are missing in the image. We allow user to submit data several times if he sees that captured information is clearly wrong. You will receive all the information that user submitted during this session. In later messages user wanted to change information that was received incorrectly in the first messages. If only 1 dish was submitted incorrectly, user might correct only it, but not repeat the whole meal. Return the output in JSON format. In the explanation field put 1-2 short sentences explaining reason for receiving those nutrients along with meals grams for those you calculated those nutrients. This is needed for a user to check that meal was captured correctly.",
            "input": {
                "meal": {
                    "text": meal_texts
                }
            },
            "required_fields": ["calories", "carbs", "protein", "fats", "explanation"]
        }
        
        response = self.openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "user", "content": json.dumps(prompt)}
            ],
            response_format={"type": "json_object"},
            temperature=0
        )
        
        return json.loads(response.choices[0].message.content)
    
    def run(self):
        """Start the bot"""
        logger.info("Starting NutriMind bot...")
        self.application.run_polling(allowed_updates=Update.ALL_TYPES)


def main():
    """Main function"""
    try:
        bot = NutriMindBot()
        bot.run()
    except Exception as e:
        logger.error(f"Failed to start bot: {e}")
        return 1
    
    return 0


if __name__ == '__main__':
    exit(main()) 