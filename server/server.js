import 'dotenv/config';
import { Server } from '@modelcontextprotocol/sdk/server/index.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { CallToolRequestSchema, ListToolsRequestSchema } from '@modelcontextprotocol/sdk/types.js';
import mysql from 'mysql2/promise';
import { promisify } from 'util';

class SQLAssistant {
  constructor() {
    this.server = new Server(
      {
        name: 'sql-assistant',
        version: '1.0.0',
      },
      {
        capabilities: {
          tools: {},
        },
      }
    );
    
    this.db = null;
    this.config = {
      host: process.env.DB_HOST || 'localhost',
      user: process.env.DB_USER || 'root',
      password: process.env.DB_PASSWORD || '',
      database: process.env.DB_NAME || 'test',
      port: parseInt(process.env.DB_PORT || '3306'),
      charset: 'utf8mb4'
    };
    this.setupHandlers();
  }

  async initDatabase() {
    if (!this.db) {
      this.db = await mysql.createConnection(this.config);
    }
  }

  setupHandlers() {
    this.server.setRequestHandler(ListToolsRequestSchema, async () => ({
      tools: [
        {
          name: 'get_schema',
          description: 'Get database schema (tables, columns, types, relationships)',
          inputSchema: {
            type: 'object',
            properties: {
              table_name: {
                type: 'string',
                description: 'Optional: specific table name to get schema for'
              }
            }
          }
        },
        {
          name: 'execute_query',
          description: 'Execute SQL query and return results',
          inputSchema: {
            type: 'object',
            properties: {
              query: {
                type: 'string',
                description: 'SQL query to execute'
              },
              limit: {
                type: 'number',
                description: 'Optional: limit number of results (default: 100)',
                default: 100
              }
            },
            required: ['query']
          }
        },
        {
          name: 'sample_data',
          description: 'Get sample data from a table to understand data patterns',
          inputSchema: {
            type: 'object',
            properties: {
              table_name: {
                type: 'string',
                description: 'Table name to sample from'
              },
              limit: {
                type: 'number',
                description: 'Number of sample rows (default: 5)',
                default: 5
              }
            },
            required: ['table_name']
          }
        }
      ]
    }));

    this.server.setRequestHandler(CallToolRequestSchema, async (request) => {
      const { name, arguments: args } = request.params;

      if (!this.db) {
        await this.initDatabase();
      }

      try {
        switch (name) {
          case 'get_schema':
            return await this.getSchema(args.table_name);
          case 'execute_query':
            return await this.executeQuery(args.query, args.limit || 100);
          case 'sample_data':
            return await this.sampleData(args.table_name, args.limit || 5);
          default:
            throw new Error(`Unknown tool: ${name}`);
        }
      } catch (error) {
        return {
          content: [
            {
              type: 'text',
              text: `Error: ${error.message}`
            }
          ]
        };
      }
    });
  }

  async getSchema(tableName = null) {
    try {
      await this.initDatabase();
      
      let tables;
      if (tableName) {
        const [rows] = await this.db.execute(`
          SELECT TABLE_NAME as name 
          FROM information_schema.TABLES 
          WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?
        `, [this.config.database, tableName]);
        tables = rows;
      } else {
        const [rows] = await this.db.execute(`
          SELECT TABLE_NAME as name 
          FROM information_schema.TABLES 
          WHERE TABLE_SCHEMA = ? AND TABLE_TYPE = 'BASE TABLE'
        `, [this.config.database]);
        tables = rows;
      }

      const schema = {};
      
      for (const table of tables) {
        // Get columns
        const [columns] = await this.db.execute(`
          SELECT 
            COLUMN_NAME as name,
            DATA_TYPE as type,
            IS_NULLABLE as nullable,
            COLUMN_KEY as key_type,
            COLUMN_DEFAULT as default_value,
            EXTRA as extra
          FROM information_schema.COLUMNS 
          WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?
          ORDER BY ORDINAL_POSITION
        `, [this.config.database, table.name]);

        // Get foreign keys
        const [foreignKeys] = await this.db.execute(`
          SELECT 
            COLUMN_NAME as column_name,
            REFERENCED_TABLE_NAME as references_table,
            REFERENCED_COLUMN_NAME as references_column
          FROM information_schema.KEY_COLUMN_USAGE 
          WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ? 
            AND REFERENCED_TABLE_NAME IS NOT NULL
        `, [this.config.database, table.name]);
        
        schema[table.name] = {
          columns: columns.map(col => ({
            name: col.name,
            type: col.type,
            nullable: col.nullable === 'YES',
            primary_key: col.key_type === 'PRI',
            auto_increment: col.extra.includes('auto_increment'),
            default_value: col.default_value
          })),
          foreign_keys: foreignKeys.map(fk => ({
            column: fk.column_name,
            references_table: fk.references_table,
            references_column: fk.references_column
          }))
        };
      }

      return {
        content: [
          {
            type: 'text',
            text: JSON.stringify(schema, null, 2)
          }
        ]
      };
    } catch (error) {
      throw new Error(`Schema error: ${error.message}`);
    }
  }

  async executeQuery(query, limit = 100) {
    try {
      await this.initDatabase();
      
      // Add LIMIT if not present in SELECT queries
      let finalQuery = query.trim();
      if (finalQuery.toLowerCase().startsWith('select') && 
          !finalQuery.toLowerCase().includes('limit')) {
        finalQuery += ` LIMIT ${limit}`;
      }

      const [results] = await this.db.execute(finalQuery);
      
      return {
        content: [
          {
            type: 'text',
            text: JSON.stringify({
              query: finalQuery,
              rows_returned: results.length,
              results: results
            }, null, 2)
          }
        ]
      };
    } catch (error) {
      throw new Error(`Query execution error: ${error.message}`);
    }
  }

  async sampleData(tableName, limit = 5) {
    try {
      await this.initDatabase();
      
      const [results] = await this.db.execute(`SELECT * FROM ?? LIMIT ?`, [tableName, limit]);
      
      return {
        content: [
          {
            type: 'text',
            text: JSON.stringify({
              table: tableName,
              sample_rows: results.length,
              data: results
            }, null, 2)
          }
        ]
      };
    } catch (error) {
      throw new Error(`Sample data error: ${error.message}`);
    }
  }

  async run() {
    const transport = new StdioServerTransport();
    await this.server.connect(transport);
    console.error('SQL Assistant MCP server running on stdio');
  }
}

// Run the server
const server = new SQLAssistant();
server.run().catch(console.error);