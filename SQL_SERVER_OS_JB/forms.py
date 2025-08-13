from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField, BooleanField, SubmitField, FileField, SelectField, TextAreaField, DateField
from wtforms.validators import DataRequired, Email

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember_me = BooleanField('Remember Me')
    submit = SubmitField('Login')

class RegisterForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    phone = StringField('Phone', validators=[DataRequired()])
    sector = StringField('Sector', validators=[DataRequired()])
    is_viewer = BooleanField('Visualizador')
    submit = SubmitField('Register')

class OSForm(FlaskForm):
    file = FileField('File', validators=[DataRequired()])
    materiais_file = FileField('Materiais File')
    additional_file = FileField('Additional File')
    additional_file_title = StringField('Additional File Title')
    name = StringField('Name')
    pipedrive_link = StringField('Link do Pipedrive')
    data_implantacao = DateField('Data da Implantação', format='%Y-%m-%d')
    numero_contrato = StringField('Número do Contrato', validators=[DataRequired()])  # Adicione o validator DataRequired

    rh = BooleanField('RH')
    semst = BooleanField('SEMST')
    comercial = BooleanField('COMERCIAL')
    financeiro = BooleanField('FINANCEIRO')
    suprimentos = BooleanField('SUPRIMENTOS')
    operacional = BooleanField('OPERACIONAL')
    dp = BooleanField('DP')
    ti = BooleanField('TI')
    contabilidade = BooleanField('CONTABILIDADE')
    diretoria = BooleanField('DIRETORIA')

    vale_transporte = SelectField('Vale Transporte', choices=[
        ('', ''),  # Opção em branco
        ('A2', 'A2'),
        ('A3', 'A3'),
        ('A4', 'A4'),
        ('Não contém', 'Não contém')
    ])

    material = SelectField('Material', choices=[('', ''), ('sim', 'Sim'), ('nao', 'Não')])
    equipamento = SelectField('Equipamento', choices=[('', ''), ('sim', 'Sim'), ('nao', 'Não')])
    cartao_produtividade = SelectField('Cartão Produtividade', choices=[('', ''), ('sim', 'Sim'), ('nao', 'Não')])
    cesta_basica = SelectField('Cesta Básica', choices=[('', ''), ('sim', 'Sim'), ('nao', 'Não')])
    cartao_combustivel = SelectField('Cartão Combustível', choices=[('', ''), ('sim', 'Sim'), ('nao', 'Não')])
    plano_saude = SelectField('Plano de Saúde', choices=[
        ('', 'Selecione...'),
        ('sim', 'Sim'),
        ('nao', 'Não')
    ], coerce=str)
    contratar_funcionario_proprio = SelectField('Contratar Funcionário Próprio', choices=[('', ''), ('sim', 'Sim'), ('nao', 'Não'), ('talvez', 'Talvez')])

    empresa_simples = SelectField('Empresa enquadra no simples nacional?', choices=[('', ''), ('sim', 'Sim'), ('nao', 'Não')])
    retencao_issqn = SelectField('Empresa retém o ISSQN?', choices=[('', ''), ('sim', 'Sim'), ('nao', 'Não')])
    administradora = SelectField('Tem administradora?', choices=[('', ''), ('sim', 'Sim'), ('nao', 'Não')])
    administradora_nome = StringField('Qual administradora?')
    email_faturamento = StringField('E-mail para envio de faturamento')
    responsavel_financeiro = StringField('Responsável pelo financeiro')
    telefone_financeiro = StringField('Telefone Depto Financeiro')

    submit = SubmitField('Enviar OS')

class EditOSForm(FlaskForm):
    name = StringField('Nome')
    file = FileField('Arquivo')
    materiais_file = FileField('Materiais File')
    additional_file = FileField('Additional File')
    additional_file_title = StringField('Additional File Title')
    pipedrive_link = StringField('Link do Pipedrive')
    errata_reason = TextAreaField('Errata')
    numero_contrato = StringField('Número do Contrato', validators=[DataRequired()])  # Adicione o validator DataRequired

    # CAMPOS DE SETORES (mesmo que OSForm)
    rh = BooleanField('RH')
    semst = BooleanField('SEMST')
    comercial = BooleanField('COMERCIAL')
    financeiro = BooleanField('FINANCEIRO')
    suprimentos = BooleanField('SUPRIMENTOS')
    operacional = BooleanField('OPERACIONAL')
    dp = BooleanField('DP')
    ti = BooleanField('TI')
    contabilidade = BooleanField('CONTABILIDADE')
    diretoria = BooleanField('DIRETORIA')

    vale_transporte = SelectField('Vale Transporte', choices=[
        ('', ''),  # Opção em branco
        ('A2', 'A2'),
        ('A3', 'A3'),
        ('A4', 'A4'),
        ('Não contém', 'Não contém')
    ])

    material = SelectField('Material', choices=[('', ''), ('sim', 'Sim'), ('nao', 'Não')])
    equipamento = SelectField('Equipamento', choices=[('', ''), ('sim', 'Sim'), ('nao', 'Não')])
    cartao_produtividade = SelectField('Cartão Produtividade', choices=[('', ''), ('sim', 'Sim'), ('nao', 'Não')])
    cesta_basica = SelectField('Cesta Básica', choices=[('', ''), ('sim', 'Sim'), ('nao', 'Não')])
    cartao_combustivel = SelectField('Cartão Combustível', choices=[('', ''), ('sim', 'Sim'), ('nao', 'Não')])
    plano_saude = SelectField('Plano de Saúde', choices=[
        ('', 'Selecione...'),
        ('sim', 'Sim'),
        ('nao', 'Não')
    ], coerce=str)
    contratar_funcionario_proprio = SelectField('Contratar Funcionário Próprio', choices=[('', ''), ('sim', 'Sim'), ('nao', 'Não'), ('talvez', 'Talvez')])
    
    empresa_simples = SelectField('Empresa enquadra no simples nacional?', choices=[('', ''), ('sim', 'Sim'), ('nao', 'Não')])
    retencao_issqn = SelectField('Empresa retém o ISSQN?', choices=[('', ''), ('sim', 'Sim'), ('nao', 'Não')])
    administradora = SelectField('Tem administradora?', choices=[('', ''), ('sim', 'Sim'), ('nao', 'Não')])
    administradora_nome = StringField('Qual administradora?')
    email_faturamento = StringField('E-mail para envio de faturamento')
    responsavel_financeiro = StringField('Responsável pelo financeiro')
    telefone_financeiro = StringField('Telefone Depto Financeiro')
    data_implantacao = DateField('Data da Implantação', format='%Y-%m-%d')

    
    submit = SubmitField('Salvar')

class RequestResetForm(FlaskForm):
    email = StringField('E-mail', validators=[DataRequired(), Email()])
    submit = SubmitField('Solicitar Redefinição de Senha')

class ResetPasswordForm(FlaskForm):
    password = PasswordField('Nova Senha', validators=[DataRequired()])
    submit = SubmitField('Redefinir Senha')

class UpdateProfileForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired()])
    phone = StringField('Phone', validators=[DataRequired()])
    submit = SubmitField('Update Profile')
