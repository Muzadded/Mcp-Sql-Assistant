import streamlit as st
import subprocess
import json
import os
import time
from typing import Dict, Any, Optional
import tempfile
import requests
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class MCPClient:
    def __init__(self, server_path: str, env_vars: Dict[str, str] = None):
        self.server_path = server_path
        self.env_vars = env_vars or {}
        self.process = None
        
    #Start the server
    def start_server(self):
        """Start the MCP server process"""
        env = os.environ.copy()
        env.update(self.env_vars)
        
        self.process = subprocess.Popen(
            ['node', self.server_path],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
            bufsize=0
        )
        time.sleep(1)
        
    def send_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Send a request to the MCP server"""
        if not self.process:
            self.start_server()
            
        try:
            request_json = json.dumps(request) + '\n'
            self.process.stdin.write(request_json)
            self.process.stdin.flush()
            
            response_line = self.process.stdout.readline()
            if response_line:
                return json.loads(response_line.strip())
            else:
                return {"error": "No response from server"}
                
        except Exception as e:
            return {"error": f"Communication error: {str(e)}"}
    
    def list_tools(self):
        """Get available tools from the server"""
        request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/list",
            "params": {}
        }
        return self.send_request(request)
    
    def call_tool(self, tool_name: str, arguments: Dict[str, Any]):
        """Call a specific tool"""
        request = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments
            }
        }
        return self.send_request(request)
    
    def close(self):
        """Close the MCP server process"""
        if self.process:
            self.process.terminate()
            self.process = None

class GroqLLMClient:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.groq.com/openai/v1/chat/completions"
        self.model = "llama-3.1-8b-instant"
    
    def generate_sql_from_question(self, question: str, table_info_data: list, sample_data: Dict = None) -> Dict[str, Any]:
        """Generate SQL query from natural language question using table_information data"""
        
        schema_text = self._format_table_info_for_prompt(table_info_data)
        sample_text = self._format_sample_data_for_prompt(sample_data) if sample_data else ""
        
        prompt = f"""You are an expert SQL query generator for MySQL databases. You have access to complete database schema information from the table_information table.

DATABASE SCHEMA (from table_information):
{schema_text}

{sample_text}

IMPORTANT RULES:
1. Generate ONLY valid MySQL syntax
2. Use backticks for table/column names: `table_name`, `column_name`
3. Always add LIMIT clause for SELECT queries (default: LIMIT 100)
4. Use LIKE with % wildcards for text searches: LIKE '%search%'
5. For counting questions, use COUNT(*)
6. Join tables when relationships are needed based on the schema
7. Use proper WHERE clauses for filtering
8. Pay attention to column data types and constraints
9. Consider foreign key relationships shown in the schema
10. Return only the SQL query, no explanations

QUESTION: {question}

Generate the most accurate SQL query based on the schema information:"""

        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            data = {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.1,
                "max_tokens": 500,
                "stop": [";", "\n\n"]
            }
            
            response = requests.post(self.base_url, headers=headers, json=data, timeout=30)
            response.raise_for_status()
            
            result = response.json()
            sql_query = result['choices'][0]['message']['content'].strip()
            sql_query = self._clean_sql_query(sql_query)
            
            return {
                "sql": sql_query,
                "explanation": f"Generated SQL for: {question}",
                "confidence": "high"
            }
            
        except Exception as e:
            return {
                "error": f"LLM Error: {str(e)}",
                "sql": None
            }
    
    def _format_table_info_for_prompt(self, table_info_data: list) -> str:
        """Format table_information data for the LLM prompt"""
        if not table_info_data:
            return "No schema information available."
        
        tables = {}
        for row in table_info_data:
            table_name = row.get('table_name', '')
            if table_name not in tables:
                tables[table_name] = []
            tables[table_name].append(row)
        
        schema_text = ""
        for table_name, rows in tables.items():
            schema_text += f"\nTable: `{table_name}`\n"
            if rows:
                table_details = rows[0].get('table_details', '')
                guide = rows[0].get('guide', '')
                schema_text += f"Description: {table_details}\n"
                if guide:
                    schema_text += f"Guide: {guide}\n"
        
        return schema_text
    
    def _format_sample_data_for_prompt(self, sample_data: Dict) -> str:
        """Format sample data for the LLM prompt"""
        if not sample_data:
            return ""
        
        sample_text = "\nSAMPLE DATA:\n"
        for table_name, data in sample_data.items():
            if data and len(data) > 0:
                sample_text += f"\nTable `{table_name}` sample:\n"
                for i, row in enumerate(data[:3]):
                    sample_text += f"Row {i+1}: {json.dumps(row, default=str)}\n"
        
        return sample_text
    
    def _clean_sql_query(self, sql_query: str) -> str:
        """Clean and validate the generated SQL query"""
        sql_query = sql_query.replace("```sql", "").replace("```", "")
        sql_query = sql_query.replace("SQL:", "").replace("Query:", "")
        sql_query = sql_query.rstrip(';').strip()
        
        if not sql_query.upper().startswith(('SELECT', 'SHOW', 'DESCRIBE', 'EXPLAIN')):
            lines = sql_query.split('\n')
            for line in lines:
                line = line.strip()
                if line.upper().startswith(('SELECT', 'SHOW', 'DESCRIBE', 'EXPLAIN')):
                    sql_query = line
                    break
        
        return sql_query


def get_sample_data_for_context() -> Dict[str, Any]:
    """Get sample data from tables to provide context to LLM"""
    if not st.session_state.table_info_cache:
        return {}
    
    sample_data = {}
    table_names = list(set(row.get('table_name', '') 
                          for row in st.session_state.table_info_cache 
                          if row.get('table_name')))
    
    # Get sample data from first 3 tables
    for table_name in table_names[:3]:
        try:
            response = st.session_state.mcp_client.call_tool(
                "sample_data", 
                {"table_name": table_name, "limit": 3}
            )
            
            if 'error' not in response:
                result = json.loads(response['result']['content'][0]['text'])
                sample_data[table_name] = result.get('data', [])
                
        except Exception as e:
            print(f"Could not get sample data for {table_name}: {e}")
    
    return sample_data

def init_session_state():
    """Initialize Streamlit session state"""
    if 'mcp_client' not in st.session_state:
        st.session_state.mcp_client = None
    if 'llm_client' not in st.session_state:
        st.session_state.llm_client = None
    if 'connected' not in st.session_state:
        st.session_state.connected = False
    if 'table_info_cache' not in st.session_state:
        st.session_state.table_info_cache = None
    if 'query_history' not in st.session_state:
        st.session_state.query_history = []

#Read the Special table: table_information
def load_table_information_schema():
    """Load schema information from the table_information table"""
    if not st.session_state.connected:
        return None
    
    try:
        response = st.session_state.mcp_client.call_tool(
            "execute_query",
            {"query": "SELECT * FROM `table_information`", "limit": 1000}
        )
        
        if 'error' in response:
            st.error(f"Failed to read table_information: {response['error']}")
            return None
        
        if ('result' in response and 
            'content' in response['result'] and 
            len(response['result']['content']) > 0 and
            'text' in response['result']['content'][0]):
            
            text_content = response['result']['content'][0]['text']
            if text_content.strip():
                result_data = json.loads(text_content)
                table_info_data = result_data.get('results', [])
                
                if table_info_data:
                    unique_tables = set(row.get('table_name', '') for row in table_info_data if row.get('table_name'))
                    st.success(f"✅ Loaded schema information for {len(unique_tables)} tables")
                    return table_info_data
                else:
                    st.warning("table_information table exists but contains no data")
                    return None
            else:
                st.error("Empty response from table_information query")
                return None
        else:
            st.error("Invalid response format from table_information query")
            return None
            
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        st.error(f"Error parsing table_information data: {str(e)}")
        return None

def connect_to_server(server_path: str, db_config: Dict[str, str]):
    """Connect to the MCP server and initialize LLM client"""
    try:
        if st.session_state.mcp_client:
            st.session_state.mcp_client.close()
            
        client = MCPClient(server_path, db_config)
        tools_response = client.list_tools()
        
        if 'error' in tools_response:
            st.error(f"Failed to connect to MCP server: {tools_response['error']}")
            return False
        
        # Get Groq API key from environment
        groq_api_key = os.getenv("GROQ_API_KEY")
        
        if groq_api_key:
            llm_client = GroqLLMClient(groq_api_key)
            st.session_state.llm_client = llm_client
            st.success("✅ Connected to SQL Assistant with AI-powered query generation!")
        else:
            st.warning("⚠️ GROQ_API_KEY not found in environment. LLM features will be disabled.")
            st.session_state.llm_client = None
            st.success("✅ Connected to SQL Assistant (Basic mode - no AI)")
            
        st.session_state.mcp_client = client
        st.session_state.connected = True
        return True
        
    except Exception as e:
        st.error(f"Connection failed: {str(e)}")
        return False

def natural_language_interface():
    """AI-powered natural language query interface"""
    st.subheader("🤖 AI-Powered Natural Language Queries")
    
    # Check if Groq API key is available
    groq_api_key = os.getenv("GROQ_API_KEY")
    
    if not groq_api_key:
        st.warning("⚠️ GROQ_API_KEY not found in your .env file. Please add it to enable AI features.")
        st.info("Add this line to your .env file: GROQ_API_KEY=your_actual_api_key")
        return
    
    if not st.session_state.llm_client:
        st.warning("⚠️ LLM client not available. Please connect to the database first.")
        return

    user_question = st.text_area(
        "Your question:",
        placeholder="e.g., How many users I have?",
        height=80
    )
    
    if st.button("🤖 AI Query", type="primary"):
        if user_question:
            process_ai_question(user_question)
        else:
            st.warning("Please enter a question")

def process_ai_question(question: str):
    """Process question using AI and execute the generated SQL automatically"""
    if not st.session_state.connected or not st.session_state.llm_client:
        st.warning("Please connect to the server and provide Groq API key first")
        return
    
    # Load schema if needed -> check cache
    if not st.session_state.table_info_cache:
        with st.spinner("Loading database schema..."):
            table_info_data = load_table_information_schema()
            if table_info_data:
                st.session_state.table_info_cache = table_info_data
            else:
                st.error("Failed to load schema from table_information. Please check if the table exists and contains data.")
                return
    
    # Generate SQL using AI
    with st.spinner("🤖 AI is generating SQL query..."):
        # sample_data = get_sample_data_for_context()
        sample_data = {}
        
        llm_response = st.session_state.llm_client.generate_sql_from_question(
            question, 
            st.session_state.table_info_cache, 
            sample_data
        )
        
        if 'error' in llm_response:
            st.error(f"AI Error: {llm_response['error']}")
            return
        
        generated_sql = llm_response['sql']
    
    # Display the generated SQL
    st.subheader("🧠 AI-Generated SQL")
    st.code(generated_sql, language="sql")
    
    # Execute the query immediately
    with st.spinner("⚡ Executing query..."):
        try:
            response = st.session_state.mcp_client.call_tool(
                "execute_query", 
                {"query": generated_sql, "limit": 100}
            )
            
            if 'error' in response:
                st.error(f"❌ Query execution error: {response['error']}")
                return
            
            if ('result' in response and 
                'content' in response['result'] and 
                len(response['result']['content']) > 0 and
                'text' in response['result']['content'][0]):
                
                text_content = response['result']['content'][0]['text']
                if text_content.strip():
                    result_data = json.loads(text_content)
                else:
                    st.error("❌ Empty response from query execution")
                    return
            else:
                st.error("❌ Invalid response format from query execution")
                return
            
            # Add to history
            st.session_state.query_history.append({
                'query': generated_sql,
                'original_question': question,
                'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
                'rows': result_data.get('rows_returned', 0),
                'ai_generated': True
            })
            
            # Show success and results
            rows_count = result_data.get('rows_returned', 0)
            st.success(f"✅ Query executed successfully! Found {rows_count} result(s)")
            
            # Display results
            if result_data.get('results'):
                st.subheader("📊 Query Results")
                
                # Show results in a dataframe
                results_df = result_data['results']
                st.dataframe(results_df, use_container_width=True)
                
                # Show summary info
                if len(results_df) > 0:
                    st.info(f"📈 Showing {len(results_df)} row(s) • Click on columns to sort • Use search to filter")
                
                # Download option
                csv = json.dumps(results_df, indent=2)
                st.download_button(
                    label="📥 Download Results (JSON)",
                    data=csv,
                    file_name=f"ai_query_results_{int(time.time())}.json",
                    mime="application/json"
                )
            else:
                st.info("ℹ️ Query executed successfully but returned no results.")
                
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            st.error(f"❌ Failed to parse query results: {str(e)}")
            st.info("💡 This might be a server communication issue. Try reconnecting.")

def sql_interface():
    """Direct SQL query interface"""
    st.subheader("💻 Direct SQL Query")
    
    sql_query = st.text_area(
        "Enter your SQL query:",
        placeholder="SELECT * FROM `products` WHERE `name` LIKE '%cargo%' LIMIT 10",
        height=100
    )
    
    col1, col2 = st.columns([1, 1])
    
    with col1:
        limit = st.number_input("Result limit:", min_value=1, max_value=1000, value=100)
    
    with col2:
        if st.button("▶️ Execute Query"):
            if sql_query:
                execute_sql_query(sql_query, limit)
            else:
                st.warning("Please enter a SQL query")

def execute_sql_query(query: str, limit: int):
    """Execute SQL query"""
    if not st.session_state.connected:
        st.warning("Please connect to the server first")
        return
    
    with st.spinner("Executing query..."):
        response = st.session_state.mcp_client.call_tool(
            "execute_query", 
            {"query": query, "limit": limit}
        )
        
        if 'error' in response:
            st.error(f"Query error: {response['error']}")
            return
        
        try:
            if ('result' in response and 
                'content' in response['result'] and 
                len(response['result']['content']) > 0 and
                'text' in response['result']['content'][0]):
                
                text_content = response['result']['content'][0]['text']
                if text_content.strip():
                    result_data = json.loads(text_content)
                else:
                    st.error("Empty response from query execution")
                    return
            else:
                st.error("Invalid response format from query execution")
                return
            
            st.session_state.query_history.append({
                'query': query,
                'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
                'rows': result_data.get('rows_returned', 0),
                'ai_generated': False
            })
            
            st.success(f"✅ Query executed successfully! ({result_data.get('rows_returned', 0)} rows)")
            
            if result_data.get('results'):
                st.subheader("📊 Results")
                st.dataframe(result_data['results'])
                
                if result_data['results']:
                    csv = json.dumps(result_data['results'], indent=2)
                    st.download_button(
                        label="📥 Download Results (JSON)",
                        data=csv,
                        file_name=f"query_results_{int(time.time())}.json",
                        mime="application/json"
                    )
            else:
                st.info("Query executed but returned no results.")
                
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            st.error(f"Failed to parse results: {str(e)}")

def display_schema():
    """Display database schema from table_information"""
    if not st.session_state.connected:
        st.warning("Please connect to the server first")
        return
        
    if st.button("🔍 Load Schema from table_information"):
        with st.spinner("Loading schema from table_information..."):
            table_info_data = load_table_information_schema()
            
            if not table_info_data:
                st.error("Failed to load schema from table_information table")
                return
            
            st.session_state.table_info_cache = table_info_data
            
            tables = {}
            for row in table_info_data:
                table_name = row.get('table_name', '')
                if table_name:
                    if table_name not in tables:
                        tables[table_name] = []
                    tables[table_name].append(row)
            
            st.subheader("📋 Database Schema (from table_information)")
            
            for table_name, table_rows in tables.items():
                with st.expander(f"Table: {table_name}"):
                    if table_rows:
                        table_details = table_rows[0].get('table_details', 'No details available')
                        st.write(f"**Description:** {table_details}")
                        
                        guide = table_rows[0].get('guide', '')
                        if guide:
                            st.write(f"**Guide:** {guide}")
                    
                    st.write("**Table Information:**")
                    df_data = []
                    for row in table_rows:
                        df_data.append({
                            'ID': row.get('id', ''),
                            'Table Name': row.get('table_name', ''),
                            'Table Details': row.get('table_details', ''),
                            'Guide': row.get('guide', '')
                        })
                    
                    if df_data:
                        st.dataframe(df_data)

def query_history_interface():
    """Query history interface"""
    st.subheader("📜 Query History")
    
    if not st.session_state.query_history:
        st.info("No queries executed yet.")
        return
    
    for i, query_info in enumerate(reversed(st.session_state.query_history[-10:])):
        ai_badge = "🤖 AI" if query_info.get('ai_generated', False) else "👤 Manual"
        title = f"{ai_badge} Query {len(st.session_state.query_history) - i}: {query_info['timestamp']}"
        
        with st.expander(title):
            if query_info.get('original_question'):
                st.write(f"**Original Question:** {query_info['original_question']}")
            st.code(query_info['query'], language="sql")
            st.write(f"**Rows returned:** {query_info['rows']}")

def main():
    st.set_page_config(
        page_title="AI SQL Assistant",
        page_icon="🤖",
        layout="wide"
    )
    
    st.title("🤖 AI-Powered SQL Assistant")
    st.markdown("Connect to your MySQL database and ask questions in natural language with **Llama-3.1-8b-instant**!")
    
    init_session_state()
    
    # Sidebar for connection
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # Show API key status
        groq_api_key = os.getenv("GROQ_API_KEY")
        st.subheader("🤖 AI Configuration")
        if groq_api_key:
            st.success("✅ Groq API Key loaded from .env file")
        else:
            st.error("❌ GROQ_API_KEY not found in .env file")
            st.info("Add GROQ_API_KEY=your_key to your .env file")
        
        st.subheader("🗄️ Database Connection")
        server_path = st.text_input(
            "Server Path:",
            value="./server.js",
            help="Path to your MCP server.js file"
        )
        
        db_host = st.text_input("Host:", value="localhost")
        db_user = st.text_input("Username:", value="root")
        db_password = st.text_input("Password:", type="password")
        db_name = st.text_input("Database Name:")
        db_port = st.text_input("Port:", value="3306")
        
        if st.button("🔌 Connect"):
            if all([server_path, db_host, db_user, db_name]):
                db_config = {
                    "DB_HOST": db_host,
                    "DB_USER": db_user,
                    "DB_PASSWORD": db_password,
                    "DB_NAME": db_name,
                    "DB_PORT": db_port
                }
                connect_to_server(server_path, db_config)
            else:
                st.error("Please fill in all required database fields")
        
        if st.session_state.connected:
            ai_status = "🤖 AI Enabled" if st.session_state.llm_client else "🔧 Basic Mode"
            st.success(f"✅ Connected - {ai_status}")
            if st.button("❌ Disconnect"):
                if st.session_state.mcp_client:
                    st.session_state.mcp_client.close()
                st.session_state.connected = False
                st.session_state.mcp_client = None
                st.session_state.llm_client = None
                st.rerun()
    
    # Main interface tabs
    if st.session_state.connected:
        tab1, tab2, tab3, tab4 = st.tabs([
            "🤖 AI Queries", 
            "💻 SQL Query", 
            "📋 Schema",
            "📜 History"
        ])
        
        with tab1:
            natural_language_interface()
        
        with tab2:
            sql_interface()
            
        with tab3:
            display_schema()
            
        with tab4:
            query_history_interface()
    
    else:
        st.info("👈 Please connect to your database using the sidebar to get started!")

if __name__ == "__main__":
    main()