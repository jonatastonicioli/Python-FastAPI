from fastapi import APIRouter, HTTPException
from fastapi import Depends #antes de processar essa rota me de o retorno dessa funcao como paremetro!
from sqlalchemy.orm import Session
from dependencies import pegar_sessao, verificar_token
from schemas import PedidoSchema, ItemPedidoSchema
from models import Pedido, Usuario, ItensPedido



order_router = APIRouter(prefix="/pedidos", tags=["Rotas de Pedidos"], dependencies = [Depends(verificar_token)]) 
#O depends verificar token exige que em todas as rotas de pedidos seja passado um token no header da requisição "Authorization: Bearer <token>" para ser verificado
#Mas, para pegar o usuario que a funcao verificar_token retorna é necessário passar ela em cada rota individualmente


@order_router.get("/") #para criar uma rota vai usar o roteador + indicar o tipo de requisicao get/post/put/delete + o novo caminho + criar uma funcao
#nesse caso o caminho é dominio.com/pedidos 
async def pedidos():
    """
    Essa e a rota padrão de pedidos. Todas as rotas dos pedidos precisam de autenticação
    """
    return {"mensagem": "Você acessou a rota pedidos"} #dicionario


@order_router.post("/pedido")
async def criar_pedido(schema_pedido: PedidoSchema, session: Session = Depends(pegar_sessao)): #para criar um pedido so precisa passar o id do usuario
    #pois o status e o preco serao calculados dps

    novo_pedido = Pedido(usuario = schema_pedido.id_usuario) 
    session.add(novo_pedido)
    session.commit()
    return{"mensagem": f"Seu pedido foi criado com sucesso. ID do Pedido: {novo_pedido.id}"}


@order_router.post("pedido/cancelar/{id_pedido}") #Níveis de acesso e Lazyloaded
async def cancelar_pedido(id_pedido: int, session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):

    pedido = session.query(Pedido).filter(Pedido.id == id_pedido).first()

    if not pedido:
        raise HTTPException(status_code=404, detail="Esse pedido não existe")

    if not usuario.admin and usuario.id != pedido.usuario: #Se o usuário não é admin e não foi esse usuário que fez esse pedido
    #usuario.id = usuario extraido do JWT do header da requisicao
        raise HTTPException(status_code=402, detail="Você não é autorizado para cancelar esse pedido")

    pedido.status = "CANCELADO"
    session.commit()

    return{
        "mensagem":f"O pedido {pedido.id} foi cancelado com sucesso!", #Usar pedido.id para fazer o lazyloaded para dps conseguir printar o pedido
        "pedido": pedido
    }


@order_router.get("/listar")
async def listar_pedido(session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):


    if not usuario.admin:
        raise HTTPException(status_code=401, detail="Você não é autorizado para cancelar esse pedido")    
    
    lista = session.query(Pedido).all()

    return {
        "lista": lista
    }


@order_router.post("/pedido/adicionar-item/{id_pedido}")
async def adicionar_item(id_pedido: int, schema_item_pedido: ItemPedidoSchema, usuario: Usuario = Depends(verificar_token), session: Session = Depends(pegar_sessao)):

    pedido = session.query(Pedido).filter(id_pedido == Pedido.id).first()

    if not pedido:
        raise HTTPException(status_code=400, detail="Pedido não existente")

    elif not usuario.admin and pedido.usuario != usuario.id: #verifica se quem está adicionando o item nesse pedido é realmente o criador do pedido
        #usuario.id(usuario extraido do JWT token), pedido.usuario = usuario extraido do id_pedido passado para a rota
        raise HTTPException(status_code=401, detail="Você não é dono desse pedido")    

    novo_item = ItensPedido(quantidade = schema_item_pedido.quantidade,
                            sabor=schema_item_pedido.sabor, 
                            tamanho=schema_item_pedido.tamanho,
                            preco_unitario = schema_item_pedido.preco_unitario, 
                            pedido = id_pedido) #adiciona o item_pedido para o pedido especifico

    pedido.calcular_preco()
    session.add(novo_item)
    session.commit()

    return{
        "mensagem": f"Um item foi adicionado ao pedido {id_pedido}",
        "item_id": novo_item.id,
        "preco_pedido": pedido.preco
    }







       




 