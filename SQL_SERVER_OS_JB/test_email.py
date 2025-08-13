from app import create_app, send_email_notification
import os

def test_email():
    app = create_app()
    with app.app_context():
        # Teste de envio para setores
        email = "teste@jbconservadora.com.br"
        subject = "Teste de Email - Sistema OS"
        message = "Este é um email de teste do sistema de OS."
        os_id = 1
        os_name = "OS de Teste"
        
        print("Iniciando teste de envio de email...")
        print(f"Email: {email}")
        print(f"Assunto: {subject}")
        print(f"Mensagem: {message}")
        
        # Teste sem anexos
        print("\nTestando envio sem anexos...")
        result = send_email_notification(email, subject, message, os_id, os_name)
        print(f"Resultado: {'Sucesso' if result else 'Falha'}")
        
        # Teste com anexos
        print("\nTestando envio com anexos...")
        attachments = []
        if os.path.exists('uploads/test.pdf'):
            attachments.append('uploads/test.pdf')
        result = send_email_notification(email, subject, message, os_id, os_name, attachments=attachments)
        print(f"Resultado: {'Sucesso' if result else 'Falha'}")
        
        # Teste para Pipedrive
        print("\nTestando envio para Pipedrive...")
        pipedrive_email = "pipedrive@jbconservadora.com.br"
        result = send_email_notification(pipedrive_email, subject, message, os_id, os_name, pipedrive=True)
        print(f"Resultado: {'Sucesso' if result else 'Falha'}")

if __name__ == "__main__":
    test_email() 