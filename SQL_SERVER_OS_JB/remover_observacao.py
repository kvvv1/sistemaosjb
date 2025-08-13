import pyodbc

# Configuração da conexão
conn_str = (
    'DRIVER={ODBC Driver 18 for SQL Server};'
    'SERVER=srvdb01;DATABASE=SistemaOS;UID=sa;PWD=jblimpeza2015;'
    'TrustServerCertificate=yes;'
)

# Conectando ao banco de dados
try:
    conn = pyodbc.connect(conn_str)
    cursor = conn.cursor()

    # Deletando as linhas
    delete_query = """
    DELETE FROM observations WHERE id IN (301, 302);
    """
    cursor.execute(delete_query)
    conn.commit()

    print("Linhas deletadas com sucesso.")

except pyodbc.Error as e:
    print(f"Erro ao conectar ou executar a consulta: {e}")

finally:
    if 'conn' in locals() and conn:
        conn.close()
