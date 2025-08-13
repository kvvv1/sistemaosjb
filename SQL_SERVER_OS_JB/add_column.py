import sqlite3

def add_column_ativo_if_not_exists():
    conn = sqlite3.connect('site.db')
    c = conn.cursor()

    # Verificar se a coluna 'ativo' já existe na tabela 'users'
    c.execute("PRAGMA table_info(users)")
    columns = [column[1] for column in c.fetchall()]
    if 'ativo' not in columns:
        # Adicionar a coluna 'ativo' com o valor padrão 0 (ativo)
        c.execute('ALTER TABLE users ADD COLUMN ativo INTEGER DEFAULT 0')
        conn.commit()
        print("Coluna 'ativo' adicionada com sucesso.")

    # Atualizar todos os usuários existentes para garantir que comecem como ativos (ativo = 0)
    c.execute('UPDATE users SET ativo = 0')
    conn.commit()

    print("Todos os usuários existentes foram configurados como ativos (ativo = 0).")
    conn.close()

if __name__ == "__main__":
    add_column_ativo_if_not_exists()
