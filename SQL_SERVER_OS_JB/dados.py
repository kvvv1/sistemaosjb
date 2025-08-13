import pyodbc
import pandas as pd

# Configuração da conexão com o SQL Server
conn_str = (
    'DRIVER={ODBC Driver 18 for SQL Server};'
    'SERVER=srvdb01;DATABASE=SistemaOS;UID=sa;PWD=jblimpeza2015;'
    'TrustServerCertificate=yes;'
)
conn = pyodbc.connect(conn_str)

# Consulta para listar todas as tabelas no banco de dados
cursor = conn.cursor()
cursor.execute("SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE = 'BASE TABLE'")
tables = cursor.fetchall()

# Iterar sobre cada tabela e exportar para CSV
for table in tables:
    table_name = table[0]
    print(f"Exportando a tabela {table_name}...")
    
    # Ler os dados da tabela
    df = pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
    
    # Exportar os dados para um arquivo CSV
    df.to_csv(f"{table_name}_export.csv", index=False, encoding='utf-8-sig')

# Fechar a conexão
conn.close()
print("Exportação concluída!")
