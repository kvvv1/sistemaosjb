import pyodbc
from werkzeug.security import generate_password_hash

# Função para conectar ao SQL Server 2008
def connect_to_sql_server():
    conn_str = (
        'DRIVER={ODBC Driver 18 for SQL Server};'
        'SERVER=srvdb01;DATABASE=SistemaOS;UID=sa;PWD=jblimpeza2015;'
        'TrustServerCertificate=yes;'
    )
    try:
        connection = pyodbc.connect(conn_str)
        return connection
    except pyodbc.Error as e:
        print("Erro ao conectar ao banco de dados:", e)
        return None

# Função para adicionar usuário administrador
def add_admin_user():
    conn = connect_to_sql_server()
    if not conn:
        print("Erro de conexão com o banco de dados.")
        return

    cursor = conn.cursor()
    
    # Detalhes do novo usuário administrador
    username = 'kaike.vittor'
    password = generate_password_hash('794613852', method='sha256')  # Hash da senha
    email = 'kaike.vittor@example.com'  # Substitua pelo email desejado
    phone = '123456789'  # Substitua pelo telefone desejado
    sector = 'ADMIN'
    is_viewer = 0  # 0 para não visualizador
    ativo = 0  # 0 para ativo

    try:
        cursor.execute('''
            INSERT INTO users (username, password, email, phone, sector, is_viewer, ativo)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (username, password, email, phone, sector, is_viewer, ativo))
        
        conn.commit()
        print("Usuário administrador 'kaike.vittor' adicionado com sucesso.")
    
    except Exception as e:
        print(f"Erro ao adicionar o usuário: {e}")
    
    finally:
        conn.close()

# Executa a função ao rodar o script
if __name__ == '__main__':
    add_admin_user()
