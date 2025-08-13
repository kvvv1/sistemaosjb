import os
class Config:
    SECRET_KEY = 'you-will-never-guess'  # Substitua com sua chave secreta
    SQLALCHEMY_DATABASE_URI = 'sqlite:///site.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SERVER_NAME = '192.168.1.64:8080'
    MAIL_SERVER = 'smtp.sendgrid.net'
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USERNAME = 'apikey'
    MAIL_PASSWORD = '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'
    ADMINS = ['kaikevns1@gmail.com']
    UPLOAD_FOLDER = 'static/uploads'
    SENDGRID_API_KEY = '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'
    SENDER_EMAIL = 'os@jbconservadora.com.br'
    SECURITY_PASSWORD_SALT = os.environ.get('SECURITY_PASSWORD_SALT') or 'your-password-salt'
    # Configurações do Pipedrive
    PIPEDRIVE_API_KEY = '1d7e884f19058f164879f8b3aa09b08a95e994a9'  # Token da API do Pipedrive
    PIPEDRIVE_DOMAIN = 'jbconservadora3'  # Domínio do Pipedrive

