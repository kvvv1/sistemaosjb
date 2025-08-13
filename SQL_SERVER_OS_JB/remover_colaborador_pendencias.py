import sqlite3
from datetime import datetime

def remover_usuario_pendente(user_id):
    try:
        conn = sqlite3.connect('site.db')
        c = conn.cursor()

        # Definir o timestamp atual para o registro de alterações
        current_timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # Atualizar os setores onde o usuário estava pendente (viewed = 0) para removê-lo
        c.execute('''
            UPDATE sector 
            SET user_id = NULL, status = 'PENDENTE', accepted_by = NULL, accepted_at = NULL, viewed = 0
            WHERE user_id = ? AND viewed = 0
        ''', (user_id,))
        print(f"Usuário {user_id} removido de OS pendentes.")

        # Manter o aceite para os setores onde o usuário já aceitou (viewed = 1)
        # Somente remova o user_id, mas mantenha os registros de aceite intactos
        c.execute('''
            UPDATE sector 
            SET user_id = NULL 
            WHERE user_id = ? AND viewed = 1
        ''', (user_id,))
        print(f"Usuário {user_id} removido de setores aceitos, mantendo registros.")

        # Adicionar uma observação sobre a remoção do usuário em todas as OS onde ele foi removido
        c.execute('''
            SELECT os_id FROM sector WHERE user_id IS NULL AND viewed = 1
        ''')
        os_ids = c.fetchall()

        for os_id in os_ids:
            c.execute('''
                INSERT INTO observations (os_id, sector, observation, created_at, responsible)
                VALUES (?, ?, ?, ?, ?)
            ''', (os_id[0], 'Sistema', f'Usuário {user_id} removido do sistema.', current_timestamp, 'Sistema'))

        # Remover o usuário da tabela de usuários
        c.execute('DELETE FROM users WHERE id = ?', (user_id,))
        print(f"Usuário {user_id} removido do sistema.")

        # Confirmar as mudanças no banco de dados
        conn.commit()
        conn.close()

        print("Remoção completa.")
    except Exception as e:
        print(f"Erro: {e}")
        conn.rollback()
        conn.close()

# Executar a função para remover o usuário
remover_usuario_pendente(46)
