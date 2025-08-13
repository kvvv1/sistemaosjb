import pyodbc

def connect_to_sql_server():
    conn_str = (
        'DRIVER={ODBC Driver 18 for SQL Server};'
        'SERVER=srvdb01;DATABASE=SistemaOS;UID=sa;PWD=jblimpeza2015;'
        'TrustServerCertificate=yes;'
    )
    return pyodbc.connect(conn_str)

def update_status(new_status, os_id):
    try:
        # Conecta ao banco de dados
        conn = connect_to_sql_server()
        cursor = conn.cursor()

        # Atualiza o status na tabela dbo.os
        update_query = "UPDATE dbo.os SET status = ? WHERE id = ?"
        cursor.execute(update_query, (new_status, os_id))

        # Confirma a transação
        conn.commit()

        print(f"Status da OS com ID {os_id} atualizado para '{new_status}' com sucesso!")

    except Exception as e:
        print(f"Erro ao atualizar status: {e}")
    finally:
        # Fecha a conexão
        if 'conn' in locals():
            conn.close()

# Exemplo de uso
if __name__ == "__main__":
    os_id = 671  # Substitua pelo ID da OS que deseja atualizar
    new_status = "PENDENTE"  # Substitua pelo novo status desejado
    update_status(new_status, os_id)
