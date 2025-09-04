# 🤖 AI-Powered SQL Assistant

An intelligent SQL assistant that allows you to query your MySQL database using natural language. Built with Streamlit, Node.js MCP (Model Context Protocol), and powered by Groq's Llama-3.1-8b-instant model.

## ✨ Features

- 🤖 **Natural Language to SQL**: Ask questions in plain English and get SQL queries generated automatically
- 💻 **Direct SQL Interface**: Execute SQL queries directly with syntax highlighting
- 📋 **Smart Schema Detection**: Automatically loads and displays database schema information
- 📊 **Interactive Results**: View query results in beautiful, sortable tables
- 📜 **Query History**: Track all your queries with timestamps and result counts
- 🔄 **Real-time Execution**: Immediate query execution with detailed feedback
- 📁 **Export Results**: Download query results as JSON files

## 🏗️ Architecture

The project consists of two main components:

1. **MCP Server** (`server.js`): Node.js server that handles MySQL database operations
2. **Streamlit App** (`main.py`): Web interface for user interactions and AI-powered query generation

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Streamlit     │◄──►│   MCP Server     │◄──►│   MySQL DB      │
│   Frontend      │    │   (Node.js)      │    │                 │
└─────────────────┘    └──────────────────┘    └─────────────────┘
         │                                               ▲
         ▼                                               │
┌─────────────────┐                              ┌─────────────────┐
│   Groq API      │                              │table_information│
│   (Llama 3.1)   │                              │   (Optional)    │
└─────────────────┘                              └─────────────────┘
```

## 🚀 Quick Start

### Prerequisites

- **Node.js** 
- **Python** 
- **MySQL** database
- **Groq API Key** (free from [console.groq.com](https://console.groq.com))

### 1. Clone the Repository

```bash
git clone <your-repo-url>
cd ai-sql-assistant
```

### 2. Install All the Dependencies

```bash
pip install -r requirements.txt
```

### 3. Set Up Environment Variables

Create a `.env` file in the project root:

```env
# Database Configuration
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=your_database_name
DB_PORT=3306

# Groq API Configuration
GROQ_API_KEY=your_groq_api_key_here
```

### 4. (Optional) Create Enhanced Schema Table

For better AI query generation, create a `table_information` table in your database:

```sql
CREATE TABLE `table_information` (
  `id` int AUTO_INCREMENT PRIMARY KEY,
  `table_name` varchar(255) NOT NULL,
  `table_details` text,
  `guide` text
);

-- Example data
INSERT INTO `table_information` (`table_name`, `table_details`, `guide`) VALUES
('users', 'Contains user account information including personal details and authentication data', 'Use for user-related queries. Primary key is id.'),
('products', 'Product catalog with pricing, descriptions, and inventory', 'Use for product searches and inventory queries. Join with categories via category_id.'),
('orders', 'Customer order history and transaction records', 'Use for sales analysis and order tracking. Links to users via user_id.');
```

### 5. Start the Application

**Terminal 1** - Start the Streamlit App:
```bash
streamlit run main.py
```

### 7. Access the Application

Open your browser and navigate to: `http://localhost:8501`

## 🎯 Usage Guide

### Connecting to Your Database

1. Open the app in your browser
2. Use the sidebar to configure your database connection
3. Enter your database credentials
4. Click "🔌 Connect"

### AI-Powered Queries

1. Go to the "🤖 AI Queries" tab
2. Type your question in natural language:
   - "How many users do I have?"
   - "Show me the top 10 products by price"
   - "What are the recent orders from this month?"
3. Click "🤖 AI Query"
4. The system will generate and execute the SQL automatically

### Direct SQL Queries

1. Go to the "💻 SQL Query" tab
2. Write your SQL query directly
3. Set the result limit
4. Click "▶️ Execute Query"

### Schema Exploration

1. Go to the "📋 Schema" tab
2. Click "🔍 Load Schema from table_information"
3. Browse your database structure with detailed descriptions

## 🛠️ Configuration

### Database Support

Currently supports **MySQL** databases. The connection uses these environment variables:

- `DB_HOST`: Database host (default: localhost)
- `DB_USER`: Database username (default: root)  
- `DB_PASSWORD`: Database password
- `DB_NAME`: Database name
- `DB_PORT`: Database port (default: 3306)

### AI Configuration

The app uses Groq's Llama-3.1-8b-instant model for natural language processing:

- `GROQ_API_KEY`: Your Groq API key (required for AI features)
- Model: `llama-3.1-8b-instant`
- Temperature: 0.1 (for consistent results)
- Max tokens: 500

## 📁 Project Structure

```
ai-sql-assistant/
server
    ├── server.js           # MCP server for database operations
    ├── test.js             # Database connection testing
├── main.py                # Streamlit web application
├── requirements.txt       # Python dependencies
├── .env                   # Environment variables (create this)
├── package.json          # Node.js dependencies (create this)
└── README.md             # This file
```

## 🔧 Troubleshooting

### Common Issues

**1. "Failed to connect to MCP server"**
- Ensure Node.js server is running (`node server.js`)
- Check database credentials in `.env` file
- Verify MySQL is running and accessible

**2. "GROQ_API_KEY not found"**
- Add your Groq API key to the `.env` file
- Restart the Streamlit application
- Get a free API key from [console.groq.com](https://console.groq.com)

**3. "Failed to load schema from table_information"**
- The `table_information` table is optional
- The app will work without it but with reduced AI accuracy
- Create the table using the SQL provided above

**4. "Query execution error"**
- Check your SQL syntax
- Ensure table/column names exist in your database
- Use backticks around table/column names: `` `table_name` ``

### Performance Tips

- Use the result limit feature for large datasets
- Create indexes on frequently queried columns
- Add detailed descriptions to the `table_information` table for better AI results

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 🙏 Acknowledgments

- [Groq](https://groq.com/) for the powerful LLM API
- [Streamlit](https://streamlit.io/) for the amazing web framework
- [Model Context Protocol](https://github.com/modelcontextprotocol) for the server architecture
- [MySQL](https://mysql.com/) for the robust database system

## 📧 Support

If you encounter any issues or have questions:

1. Check the troubleshooting section above
2. Search existing GitHub issues
3. Create a new issue with detailed information about your problem

---

**Happy Querying! 🚀**