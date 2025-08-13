import pyodbc

conn_str = (
    'DRIVER={ODBC Driver 18 for SQL Server};'
    'SERVER=srvdb01;UID=sa;PWD=jblimpeza2015;'
    'TrustServerCertificate=yes;'
)

try:
    # Conectar ao servidor com autocommit desativado
    conn = pyodbc.connect(conn_str)
    conn.autocommit = True  # Desativa a transação automática para execução direta do comando CREATE DATABASE

    cursor = conn.cursor()

    # Script SQL para criar o banco de dados
    create_db_query = """
    IF NOT EXISTS (SELECT name FROM sys.databases WHERE name = 'SistemaOS')
    BEGIN
        CREATE DATABASE SistemaOS;
        PRINT 'Banco de dados SistemaOS criado com sucesso.';
    END
    ELSE
    BEGIN
        PRINT 'O banco de dados SistemaOS já existe.';
    END;
    """

    # Executa o script de criação do banco de dados
    cursor.execute(create_db_query)
    print("Execução do script de criação do banco de dados completa.")

except pyodbc.Error as e:
    print("Erro ao conectar ao servidor ou criar o banco de dados:", e)

finally:
    # Fechar a conexão
    cursor.close()
    conn.close()
