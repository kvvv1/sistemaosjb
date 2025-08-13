import pyodbc

# Função para conectar ao banco de dados
def connect_to_sql_server():
    conn_str = (
        'DRIVER={ODBC Driver 18 for SQL Server};'
        'SERVER=srvdb01;DATABASE=SistemaOS;UID=sa;PWD=jblimpeza2015;'
        'TrustServerCertificate=yes;'
    )
    return pyodbc.connect(conn_str)

# Função para listar tabelas e colunas
def list_tables_and_columns():
    conn = connect_to_sql_server()
    cursor = conn.cursor()

    # Consulta para obter tabelas
    cursor.execute("""
    SELECT TABLE_NAME
    FROM INFORMATION_SCHEMA.TABLES
    WHERE TABLE_TYPE = 'BASE TABLE'
    """)

    tables = cursor.fetchall()

    # Exibir tabelas e colunas
    for table in tables:
        table_name = table[0]
        print(f"\nTabela: {table_name}")

        # Consulta para obter as colunas da tabela atual
        cursor.execute("""
        SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_NAME = ?
        """, (table_name,))

        columns = cursor.fetchall()
        for column in columns:
            column_name, data_type, char_length = column
            length_info = f"({char_length})" if char_length else ""
            print(f"  - {column_name} ({data_type}{length_info})")

    conn.close()

# Executar a função
if __name__ == "__main__":
    list_tables_and_columns()
