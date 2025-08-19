# NutriMind - AI-Powered Nutrition Tracking Bot

A comprehensive Telegram bot that uses OpenAI's GPT models to help users track their nutrition, analyze meals from photos/voice/text, and provide personalized dietary recommendations. This replaces a complex n8n workflow with a single Python application.

## Features

### 🍽️ Multi-Modal Food Analysis
- 📷 **Photo Analysis**: Upload meal photos for automatic nutrition calculation using GPT-4 Vision
- 🎤 **Voice Recognition**: Describe meals verbally with OpenAI Whisper transcription
- 📝 **Text Input**: Type meal descriptions for analysis
- 🏷️ **Package Reading**: Analyze nutrition labels from food packages

### 📊 Nutrition Tracking
- 🎯 **Personal Goals**: Set custom weight, fitness, and dietary goals
- 📈 **Daily Tracking**: Monitor calories, carbs, proteins, and fats
- 🔍 **Smart Validation**: AI ensures only food-related content is processed
- 📋 **Usage Limits**: Built-in daily limits with premium user override

### 🤖 AI-Powered Recommendations
- 🍎 **Meal Suggestions**: Get personalized meal recommendations based on your progress
- ⚖️ **Balance Tracking**: Real-time daily nutrition balance with targets
- 🌍 **Multi-language**: Responds in your preferred language
- 💡 **Smart Analysis**: Contextual understanding of complex meals and corrections

### 🗄️ Data Management
- 🗃️ **PostgreSQL Database**: Robust data storage for users, meals, and tracking
- 🔐 **Secure Storage**: Environment-based configuration for API keys
- 📝 **Comprehensive Logging**: Full audit trail of operations
- ⚡ **Async Processing**: High-performance asynchronous message handling

## Prerequisites

- Python 3.8+
- PostgreSQL Database
- A Telegram Bot Token (from [@BotFather](https://t.me/botfather))
- An OpenAI API Key (from [OpenAI Platform](https://platform.openai.com/api-keys))
- Optional: Supabase account for image storage

## Installation

1. **Clone or download this project**

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up PostgreSQL Database:**
   - Install PostgreSQL on your system
   - Create a database for the bot (or use the setup script)

4. **Set up environment variables:**
   
   Copy the configuration example:
   ```bash
   cp config.example .env
   ```
   
   Edit `.env` file and add your actual values:
   ```env
   TELEGRAM_BOT_TOKEN=your_actual_bot_token_here
   OPENAI_API_KEY=your_actual_openai_api_key_here
   DATABASE_URL=postgresql://username:password@localhost/nutrimind
   
   # Optional: For image storage
   SUPABASE_URL=your_supabase_url
   SUPABASE_KEY=your_supabase_key
   ```

5. **Initialize the database:**
   ```bash
   python setup_database.py
   ```

## Getting Your Tokens

### Telegram Bot Token

1. Open Telegram and search for [@BotFather](https://t.me/botfather)
2. Start a conversation and send `/newbot`
3. Follow the prompts to create your bot
4. Copy the bot token provided by BotFather
5. Paste it into your `.env` file

### OpenAI API Key

1. Go to [OpenAI Platform](https://platform.openai.com/)
2. Sign up or log in to your account
3. Navigate to API Keys section
4. Create a new API key
5. Copy the key and paste it into your `.env` file

## Usage

1. **Run the bot:**
   ```bash
   python bot.py
   ```

2. **Start chatting:**
   - Find your bot on Telegram (using the username you gave it)
   - Send `/start` to begin
   - Set up your goals with `/submit_your_goals`
   - Start tracking your meals!

## Available Commands

- `/start` - Initialize the bot and get welcome message
- `/submit_your_goals` - Set up your personal nutrition goals and preferences
- `/get_daily_balance` - View your current daily nutrition summary
- `/get_daily_recommendations` - Get personalized meal recommendations
- `/help` - Show available commands and usage information

## How to Use

### 1. Set Up Your Profile
Send `/submit_your_goals` and provide:
- Gender (Male/Female)
- Age
- Height in cm
- Weight in kg  
- Your goal (e.g., "lose 5kg", "gain muscle", "maintain weight")

Example: *"Female, 28 years old, 165 cm, 60 kg, want to lose 5 kg"*

### 2. Track Your Meals
Send any of the following:
- 📷 **Photo**: Take a picture of your meal or food package
- 🎤 **Voice**: Record yourself describing what you ate
- 📝 **Text**: Type a description like "I had 200g chicken breast with rice"

### 3. Get Insights
- Check `/get_daily_balance` to see your progress
- Use `/get_daily_recommendations` for meal suggestions
- The bot will automatically calculate nutrition and provide feedback

## Configuration

The bot uses the following environment variables:

- `TELEGRAM_BOT_TOKEN`: Your Telegram bot token from BotFather
- `OPENAI_API_KEY`: Your OpenAI API key  
- `DATABASE_URL`: PostgreSQL database connection string
- `SUPABASE_URL`: (Optional) Supabase project URL for image storage
- `SUPABASE_KEY`: (Optional) Supabase API key

## Customization

### Daily Limits
Edit the constants in `bot.py`:
```python
DAILY_LIMIT = 3  # Change daily request limit
UNLIMITED_USERS = {user_id1, user_id2}  # Add unlimited access users
```

### AI Models
The bot uses different OpenAI models for different tasks:
- **GPT-4o**: Main nutrition analysis and recommendations
- **GPT-4o-mini**: Food detection validation and goal parsing
- **Whisper-1**: Voice transcription

You can modify these in the respective methods.

### Database Schema
Tables are automatically created:
- `users`: User profiles and nutrition targets
- `meals_raw`: Raw meal submissions (text/image/audio)
- `meals_processed`: Calculated nutrition data
- `users_requests_limits`: Daily usage tracking

## Error Handling

The bot includes comprehensive error handling:
- Invalid API keys will be logged
- Network issues are handled gracefully
- Users receive friendly error messages

## Security Notes

- Never commit your `.env` file to version control
- Keep your API keys secure and private
- Consider setting up API usage limits in your OpenAI dashboard

## Dependencies

- `python-telegram-bot==20.7` - Telegram Bot API wrapper
- `openai==1.35.0` - OpenAI API client  
- `python-dotenv==1.0.0` - Environment variable management
- `psycopg2-binary==2.9.9` - PostgreSQL database adapter
- `sqlalchemy==2.0.25` - SQL toolkit and ORM
- `pillow==10.1.0` - Image processing library
- `requests==2.31.0` - HTTP library for API calls
- `python-multipart==0.0.6` - Multipart form data parsing
- `pydub==0.25.1` - Audio file manipulation

## License

This project is open source and available under the MIT License. 