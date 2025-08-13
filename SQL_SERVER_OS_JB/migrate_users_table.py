import sqlite3
from werkzeug.security import generate_password_hash

def migrate_users_table():
    conn = sqlite3.connect('site.db')
    c = conn.cursor()
    
    # Criar tabela users sem UNIQUE no campo de email
    c.execute('''
        CREATE TABLE IF NOT EXISTS users_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT NOT NULL,
            sector TEXT NOT NULL,
            is_viewer INTEGER DEFAULT 0
        )
    ''')
    
    # Copiar dados da tabela users antiga para a nova
    c.execute('''
        INSERT INTO users_new (id, username, password, email, phone, sector, is_viewer)
        SELECT id, username, password, email, phone, sector, is_viewer FROM users
    ''')
    
    # Renomear tabelas: users -> users_old, users_new -> users
    c.execute('ALTER TABLE users RENAME TO users_old')
    c.execute('ALTER TABLE users_new RENAME TO users')
    
    # Remover tabela users_old
    c.execute('DROP TABLE users_old')
    
    conn.commit()

    # Inserir usuário padrão se não existir
    c.execute('SELECT * FROM users WHERE username = ?', ('kaike.vittor',))
    admin = c.fetchone()
    if not admin:
        hashed_password = generate_password_hash('794613852', method='sha256')
        c.execute('''
            INSERT INTO users (username, password, email, phone, sector)
            VALUES (?, ?, ?, ?, ?)
        ''', ('kaike.vittor', hashed_password, 'kaike.vittor@example.com', '1234567890', 'ADMIN'))
        conn.commit()
    conn.close()

if __name__ == '__main__':
    migrate_users_table()
    print("Migração da tabela users concluída com sucesso.")
