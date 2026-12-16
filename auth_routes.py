from fastapi import APIRouter #Roteador agrupa rotas/endpoints em um arquivo separado, dps e conectado na main com include_router
from fastapi import Depends #permite passar uma funcao como parametro para uma rota (usado nas sessions)
from fastapi import HTTPException #permite dar diferentes respostas de erro ao usuario, sem ele sempre retornaria codigo 200, que e o codigo que deu certo a requisicao
from models import Usuario, db 
from sqlalchemy.orm import Session 
from dependencies import pegar_sessao, verificar_token #importa a funcao pegar_sessao do arquivo dependencies
from main import bcrypt_context #usar o bcrypt_context declarado na main para criptografar a senha
from main import ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES, SECRET_KEY #criação do JWT token
from schemas import UsuarioSchema, LoginSchema #usando schemas para os dados nao serem enviados no URL mas sim como JSON dentro da rota
from jose import jwt, JWTError
from datetime import datetime, timedelta, timezone
from fastapi.security import OAuth2PasswordRequestForm


auth_router = APIRouter(prefix="/auth", tags=["Rotas de Autenticacao"]) #tudo de autenticacao vai estar no prefixo dominio/auth, a tag é o nome que vai estar no /docs

def criar_token(id_usuario, duracao_token = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)): #passar id_usuario obrigatoriamente, e se nao passar a duração do token
#ele durará 30 minutos que é oq está no ACCESS_TOKEN_EXPIRE_MINUTES, (30 min para access_token, 7 dias para refresh token)
   
    data_expiracao = datetime.now(timezone.utc) + duracao_token  #o token expirará 30 minutos após a hora atual (timezone.utc = fuso horário do greenwich)
    dic_info ={"sub": str(id_usuario), "exp": data_expiracao} #id_usuario = sub, exp=data_expiracao

    jwt_codificado = jwt.encode(dic_info, SECRET_KEY, ALGORITHM) #gerando o JWT token do dicionario usando a SECRETKEY e o ALGORITHM do .env

    return jwt_codificado

def autenticar_usuario (email, senha, session):
    usuario = session.query(Usuario).filter(Usuario.email==email).first() #procura se tem um usuario com um email passado como parametro
    if not usuario: #nao achou o email passado como parametro no banco
        return False
    elif not bcrypt_context.verify(senha, usuario.senha): #verifica se a senha criptografada cadastrada no banco é igual a senha passado pelo usuario, para isso tem que 
        #criptografar a senha passada pelo usuario (a funcao verify faz isso + verifica o salt, e retorna true ou false), se nao bater cai no elif
        #a senha criptografada no banco nunca é descriptografada para verificação, mas sim o post é criptografado 
        return False
    else: #se o email passado existe e a senha passada é igual a do banco a funcao retorna o objeto usuario correto
        return usuario

@auth_router.get("/")
async def home():
    """
    Essa e a rota padrão de autenticação
    """
    return {"mensagem": "Voce acessou a rota padrao de autenticacao"}

@auth_router.post("/criar_conta")
async def criar_conta(usuario_schema: UsuarioSchema, session: Session = Depends(pegar_sessao)):  #Para criar uma conta a rota post exige um nome,e-mail e senha que estao no UsuarioSchema>schemas.py e usa a pegar_sessao
#declarada no arquivo dependencies.py para conseguir acessar o banco dados. Uma boa prática e passar para função o (parametro: tipo_de_dado, parametro: tipo_de_dado)
#ao invés de usar varios parametros, é criado uma classe(Schema) que tem todos os parametros dentro dele

#async def criar_conta(email: str, senha: str, nome: str, session=Depends(pegar_sessao)): ----sem schema    
    
    usuario = session.query(Usuario).filter(Usuario.email == usuario_schema.email).first() #consulta a tabela usuario na coluna email usando a session que esta conectada com o banco e verifica
    #se o email passado como parametro ja esta no banco
    #Depends(pegar_sessao), recebe a funcao "pegar_sessao" do arquivo dependencies.py como parametro para nao ter que ficar escrevendo toda hora
    #o depends serve para passar a funcao como parametro e passar seu retorno
    
    if usuario: 
        #ja achou um usuario cadastrado com o mesmo email
        raise HTTPException(status_code=400, detail="E-mail do usuário já cadastrado!") #mensagem de erro ao usuario, usa raise ao inves de return para retornar o erro 400 e nao o codigo 200
    else: 
        #nao achou nenhum email igual ao que o usuario passou, entao efetivamente cria o usuario

        senha_criptografada = bcrypt_context.hash(usuario_schema.senha) #criando a hash com a senha do usuario importando o bcrypt_context declarado no arquivo main

        novo_usuario = Usuario(usuario_schema.nome, usuario_schema.email, senha_criptografada, usuario_schema.ativo, usuario_schema.admin)

        session.add(novo_usuario) #adiciona o novo usuário, mas ainda nao commita para o banco
        session.commit() #sobe o novo usuario para o banco

        return {"Mensagem": f"Usuário cadastrado com sucesso {usuario_schema.email}"} 

#login -> email e senha -> gera JWT token -> JWT(JSON Web Token) token é utilizado para acessar outras rotas.
@auth_router.post("/login")
async def login(login_schema: LoginSchema, session: Session = Depends(pegar_sessao)): #para realizar o login tem que receber a sessão do banco + email e senha do schema login
    
    usuario = autenticar_usuario(login_schema.email, login_schema.senha, session) #verificando se o usuario esta autenteico usando a funcao declarada no topo do auth_routes

    if not usuario: #se nao for encontrado usuario com o email passado da msg de erro
         
        raise HTTPException(status_code=400, detail = "Usuário não encontrado ou senha incorreta") #cai nos if's de autenticar usuario
    
    else:
        access_token = criar_token(usuario.id)
        refresh_token = criar_token(usuario.id, timedelta(days=7))


        return {
            "access_token": access_token, #usado para fazer as requisições
            "refresh_token": refresh_token, # gera novos access_tokens quando o atual expira (válido por 7 dias), um refresh token so é gerado qnd o usuario se logar
            "token_type": "Bearer"
        }
        # JWT TOKEN BEARER 
        # headers = {"Access-Token : Bearer {token}"}   

@auth_router.post("/login_form") 
#Rota criada para usar o "Authorize" do Swagger do fastAPI, ela realiza o login padrao com as informações passadas no formulario
#e cria um access token, o Swagger então passa esse token automaticamente para o header das próximas requisições
#(Authorization: Bearer SEU_TOKEN) para uso nas rotas bloqueados
async def login_form(dados_formulario: OAuth2PasswordRequestForm = Depends(), session: Session = Depends(pegar_sessao)): #para realizar o login tem que receber a sessão do banco + email e senha do schema login
    
    usuario = autenticar_usuario(dados_formulario.username, dados_formulario.password, session) #verificando se o usuario esta autenteico usando a funcao declarada no topo do auth_routes

    if not usuario: #se nao for encontrado usuario com o email passado da msg de erro
         
        raise HTTPException(status_code=400, detail = "Usuário não encontrado ou senha incorreta") #cai nos if's de autenticar usuario
    
    else:
        access_token = criar_token(usuario.id)

        return {
            "access_token": access_token, #usado para fazer as requisições
            "token_type": "Bearer"
        }
        

@auth_router.get("/refresh")  
async def use_refresh_token (usuario: Usuario = Depends(verificar_token)):
    #verificar se o resfresh token ainda é valido (<7 dias), se for valido vai extrair o sub (id) do jwt, vai procurar o objeto no banco com esse id, e vai retornar esse objeto


    access_token = criar_token(usuario.id)

    return {
        "access_token": access_token,
        "token_type": "Bearer"
    }



    






