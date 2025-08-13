import pyodbc

# Configuração da conexão com o SQL Server
sqlserver_conn_str = (
    'DRIVER={ODBC Driver 18 for SQL Server};'
    'SERVER=srvdb01;DATABASE=SistemaOS;UID=sa;PWD=jblimpeza2015;'
    'TrustServerCertificate=yes;'
)
sqlserver_conn = pyodbc.connect(sqlserver_conn_str)
sqlserver_cursor = sqlserver_conn.cursor()

# Função para excluir múltiplas OSs com base em uma lista de IDs
def excluir_os_por_ids(ids):
    try:
        # Exibe uma mensagem de confirmação antes de excluir
        confirmacao = input(f"Tem certeza de que deseja excluir as OSs com IDs {ids}? (s/n): ")
        if confirmacao.lower() == 's':
            # Executa o comando de exclusão para cada ID
            for os_id in ids:
                sqlserver_cursor.execute("DELETE FROM dbo.os WHERE id = ?", (os_id,))
            sqlserver_conn.commit()
            print(f"OSs com IDs {ids} excluídas com sucesso.")
        else:
            print("Operação de exclusão cancelada pelo usuário.")
    except pyodbc.Error as e:
        print(f"Erro ao tentar excluir as OSs: {e}")

# Solicita os IDs das OSs a serem excluídas
os_ids = input("Digite os IDs das OSs que deseja excluir, separados por vírgula: ")
ids = [int(id.strip()) for id in os_ids.split(',')]  # Converte os IDs para uma lista de inteiros
excluir_os_por_ids(ids)

# Fecha a conexão
sqlserver_cursor.close()
sqlserver_conn.close()
