import pyodbc

# Configuração da conexão com o SQL Server
conn_str = (
    'DRIVER={ODBC Driver 18 for SQL Server};'
    'SERVER=srvdb01;DATABASE=SistemaOS;UID=sa;PWD=jblimpeza2015;'
    'TrustServerCertificate=yes;'
)

# Função para conectar ao banco de dados SQL Server
def connect_to_sql_server():
    return pyodbc.connect(conn_str)

# Função para buscar os últimos 2 registros da tabela dbo.os
def fetch_last_two_records():
    conn = connect_to_sql_server()
    cursor = conn.cursor()

    # Consulta SQL para obter as últimas 2 linhas da tabela 'os'
    query = '''
    SELECT TOP 2 *
    FROM dbo.os
    ORDER BY created_at DESC
    '''
    cursor.execute(query)

    # Obter colunas e dados
    columns = [column[0] for column in cursor.description]
    records = cursor.fetchall()

    # Fechar a conexão
    conn.close()

    return columns, records

# Executa a função e exibe as colunas e os registros
columns, last_two_records = fetch_last_two_records()

print("Colunas:", columns)
print("Últimos dois registros:")
for record in last_two_records:
    print(record)
