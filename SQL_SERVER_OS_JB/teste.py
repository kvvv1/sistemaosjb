import sqlite3

conn = sqlite3.connect('site.db')
c = conn.cursor()

# Exemplo de atualização de datas no formato DD-MM-YYYY para YYYY-MM-DD
c.execute('''
    UPDATE os
    SET created_at = strftime('%Y-%m-%d %H:%M:%S', substr(created_at, 7, 4) || '-' || substr(created_at, 4, 2) || '-' || substr(created_at, 1, 2) || substr(created_at, 11))
    WHERE created_at LIKE '__-__-____%'  -- Apenas datas no formato DD-MM-YYYY
''')

conn.commit()
conn.close()
