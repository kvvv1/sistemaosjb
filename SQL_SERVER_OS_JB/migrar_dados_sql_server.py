import sqlite3
import pyodbc

# Configuração do SQLite
sqlite_conn = sqlite3.connect('site.db')
sqlite_cursor = sqlite_conn.cursor()

# Configuração do SQL Server
sqlserver_conn_str = (
    'DRIVER={ODBC Driver 18 for SQL Server};'
    'SERVER=srvdb01;DATABASE=SistemaOS;UID=sa;PWD=jblimpeza2015;'
    'TrustServerCertificate=yes;'
)
sqlserver_conn = pyodbc.connect(sqlserver_conn_str)
sqlserver_cursor = sqlserver_conn.cursor()

# Lista de tabelas para migração com prefixo dbo
tables = ['sector', 'observations', 'notifications', 'os', 'os_versions', 'users']

for table in tables:
    # Extrair dados da tabela SQLite
    sqlite_cursor.execute(f"SELECT * FROM {table}")
    rows = sqlite_cursor.fetchall()

    # Recuperar nomes das colunas
    column_names = [description[0] for description in sqlite_cursor.description]
    columns = ', '.join(column_names)
    placeholders = ', '.join(['?' for _ in column_names])  # Placeholders para o SQL Server

    # Definir o nome da tabela com o prefixo dbo
    sqlserver_table = f'dbo.{table}'

    # Ativar IDENTITY_INSERT se a tabela tiver uma coluna de identidade (id)
    has_identity_column = 'id' in column_names
    if has_identity_column:
        try:
            sqlserver_cursor.execute(f"SET IDENTITY_INSERT {sqlserver_table} ON")
        except pyodbc.Error as e:
            print(f"Erro ao ativar IDENTITY_INSERT para {sqlserver_table}: {e}")

    # Inserir dados na tabela do SQL Server
    insert_query = f"INSERT INTO {sqlserver_table} ({columns}) VALUES ({placeholders})"
    for row in rows:
        # Verificar se o ID já existe no SQL Server
        if has_identity_column:
            id_index = column_names.index('id')
            row_id = row[id_index]
            sqlserver_cursor.execute(f"SELECT COUNT(*) FROM {sqlserver_table} WHERE id = ?", (row_id,))
            if sqlserver_cursor.fetchone()[0] > 0:
                print(f"ID {row_id} já existe na tabela {table}, pulando este registro.")
                continue

        try:
            sqlserver_cursor.execute(insert_query, row)
        except Exception as e:
            print(f"Erro ao inserir dados na tabela {table}: {e}")
            continue

    # Desativar IDENTITY_INSERT após a inserção
    if has_identity_column:
        try:
            sqlserver_cursor.execute(f"SET IDENTITY_INSERT {sqlserver_table} OFF")
        except pyodbc.Error as e:
            print(f"Erro ao desativar IDENTITY_INSERT para {sqlserver_table}: {e}")

    # Confirmar a inserção de dados
    sqlserver_conn.commit()
    print(f"Dados migrados para a tabela {table} com sucesso.")

# Fechar conexões
sqlite_conn.close()
sqlserver_cursor.close()
sqlserver_conn.close()
print("Migração completa!")
