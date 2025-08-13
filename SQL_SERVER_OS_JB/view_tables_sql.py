import pyodbc

# Conectar ao SQL Server
conn_str = (
    'DRIVER={ODBC Driver 18 for SQL Server};'
    'SERVER=srvdb01;DATABASE=SistemaOS;UID=sa;PWD=jblimpeza2015;'
    'TrustServerCertificate=yes;'
)
conn = pyodbc.connect(conn_str)
cursor = conn.cursor()

# Obter todas as tabelas
cursor.execute("""
SELECT TABLE_NAME
FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_TYPE = 'BASE TABLE';
""")
tables = cursor.fetchall()

print("Tabelas e colunas do banco de dados SQL Server:")
for table in tables:
    table_name = table[0]
    print(f"\nTabela: {table_name}")
    cursor.execute(f"""
    SELECT COLUMN_NAME, DATA_TYPE
    FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_NAME = '{table_name}';
    """)
    columns = cursor.fetchall()
    for column in columns:
        print(f"  Coluna: {column[0]}, Tipo: {column[1]}")

# Fechar a conexão
conn.close()
