import pyodbc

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

def set_user_as_admin(username):
    conn = connect_to_sql_server()
    if not conn:
        print("Conexão falhou.")
        return
    
    try:
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE users
            SET sector = 'ADMIN',
                is_viewer = 0,
                ativo = 0
            WHERE username = ?
        ''', (username,))
        
        conn.commit()
        
        print(f"Usuário {username} foi atualizado para administrador com sucesso.")
        
        # Verifica se a atualização foi bem-sucedida
        cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
        user = cursor.fetchone()
        if user:
            print("Detalhes do usuário atualizado:")
            print(user)
        else:
            print("Usuário não encontrado.")
    
    except pyodbc.Error as e:
        print(f"Erro ao atualizar o usuário: {e}")
    finally:
        conn.close()

# Execute a função para tornar o usuário 'kaike.vittor' um administrador
set_user_as_admin('kaike.vittor')
