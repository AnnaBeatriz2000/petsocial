# PetSocial

Portal de adoção e conexão entre pessoas, tutores e ONGs. A aplicação usa Django, MySQL, HTML, JavaScript e Bootstrap.

- Protótipo: [Figma](https://www.figma.com/make/1kT8CnOWGkEgfTolfZbFzh/Pet-Social-Login-Page?t=GaJowEEYZSWFmBiV-20&fullscreen=1)
- Prévia estática: [GitHub Pages](https://annabeatriz2000.github.io/petsocial/)

> A prévia do GitHub Pages não executa o backend. Para cadastro, login, anúncios e mensagens, inicie o projeto Django seguindo as etapas abaixo.

## Requisitos

- Python 3.10 ou superior
- MySQL Server e MySQL Workbench

## Instalação no Windows

Abra um terminal na pasta do projeto e crie/ative o ambiente virtual:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Se o PowerShell bloquear a ativação, permita scripts somente nesta sessão e tente novamente:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Instale as dependências:

```powershell
pip install -r requirements.txt
```

## Configuração do MySQL

No MySQL Workbench, conecte-se ao servidor local e crie o banco vazio:

```sql
CREATE DATABASE petsocial CHARACTER SET utf8mb4;
```

Na raiz do projeto, crie o arquivo `.env` a partir do exemplo:

```powershell
Copy-Item .env.example .env
```

Edite `.env` com o usuário e a senha do seu MySQL e substitua `DJANGO_SECRET_KEY` por uma chave aleatória. O Django ativa `STRICT_TRANS_TABLES` em cada conexão para rejeitar valores inválidos ou truncados. Você pode gerar a chave com:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Não compartilhe nem envie o arquivo `.env` ao GitHub.

### Conferir a conexão no MySQL Workbench com WAMP

Abra a conexão local do WAMP no Workbench. No painel **SCHEMAS**, expanda `petsocial` clicando no triângulo ao lado do nome e, em seguida, expanda **Tables** para conferir as tabelas. A configuração deste projeto usa `DB_NAME=petsocial`, `DB_HOST=127.0.0.1` e `DB_PORT=3306`; selecione `petsocial`, não `petsocial_db`.

Neste ambiente, a conexão local `wampmysqld64` foi confirmada e o schema `petsocial` exibe as tabelas do Django.

O Django cria e atualiza as tabelas a partir das migrations; **não execute scripts SQL para criar as tabelas manualmente**. Aplique as migrations e, se desejar, crie uma conta administrativa:

```powershell
python manage.py migrate
python manage.py createsuperuser
```

## Executar

```powershell
python manage.py runserver
```

Abra <http://127.0.0.1:8000/>. A aplicação e a API devem ser acessadas pelo servidor Django, não abrindo os arquivos HTML diretamente nem usando uma extensão de servidor estático do editor.

O painel administrativo fica em <http://127.0.0.1:8000/admin/>.

### Recuperação de senha por e-mail

Em desenvolvimento, se `EMAIL_HOST` não estiver configurado, o Django usa o backend de console e imprime o link de redefinição no terminal do servidor. Para enviar e-mails de verdade, configure no `.env` o host, a porta, o usuário e a senha SMTP, `EMAIL_USE_TLS` e `DEFAULT_FROM_EMAIL`; mantenha as credenciais fora do Git. O link expira após 60 minutos por padrão (`PASSWORD_RESET_TIMEOUT`) e só pode ser usado uma vez. A resposta da solicitação não revela se o endereço está cadastrado.

### Aprovação de contas de ONG

No cadastro, uma ONG informa a razão social e um CNPJ válido, que pode ser numérico ou alfanumérico. A solicitação fica pendente até análise manual. Enquanto aguarda, a conta pode entrar e navegar, mas não pode publicar ou gerenciar pets, stories ou solicitações de adoção. Contas de ONG já existentes também ficam pendentes após a migration; seus responsáveis podem preencher os dados pelo perfil.

Para analisar uma conta:

1. Aplique as migrations na raiz do projeto, no terminal do VS Code:

   ```powershell
   python manage.py migrate
   ```

2. Inicie o servidor com `python manage.py runserver` e acesse <http://127.0.0.1:8000/admin/>.
3. Entre com uma conta administrativa, abra **Usuários** e localize a ONG.
4. Confira a razão social e o CNPJ. Para aprovar, altere **Status ONG** para **Aprovada**. Para rejeitar, escolha **Rejeitada** e informe o motivo; a razão social e o CNPJ são exigidos para aprovação.
5. Salve a alteração. O resultado e, em caso de rejeição, o motivo aparecem para a ONG no aplicativo. A organização pode corrigir os dados pelo perfil e reenviar a solicitação.

Se ainda não houver uma conta administrativa, crie uma na raiz do projeto com `python manage.py createsuperuser`.

### Acompanhamento de adoções

Depois de entrar, usuários podem abrir **Minhas adoções** no menu para consultar as solicitações enviadas e seus status: aguardando resposta, aprovada, não aprovada, concluída ou cancelada. É possível desistir enquanto a solicitação ainda aguarda resposta; o histórico é mantido e o tutor recebe uma notificação. A lista é atualizada ao abrir a tela. **Mensagens** exibe a quantidade de mensagens não lidas e atualiza as conversas automaticamente a cada cinco segundos enquanto a tela está aberta; abrir uma conversa marca as mensagens recebidas como lidas. Em **Notificações**, também podem consultar avisos de novas mensagens e decisões de adoção e marcar cada aviso como lido. Cada usuário vê apenas as próprias solicitações e notificações; tutores e ONGs aprovadas continuam usando **Meus Pets** para analisar as solicitações recebidas.

Usuários autenticados podem escolher **Denunciar anúncio** em um anúncio de outra pessoa, informar o motivo e enviar detalhes opcionais. A equipe pode abrir **Revisar denúncias** no menu administrativo, marcar a denúncia como ação tomada ou sem ação e registrar uma nota interna. O histórico é preservado, e cada usuário só pode denunciar uma vez o mesmo anúncio.

Fotos de perfil, pets e histórias aceitam JPEG ou PNG de até 800 KB. O servidor valida o conteúdo da imagem e o regrava antes de armazená-la.

### Feed vertical de vídeos

Depois de aplicar as migrations, entre na conta e abra **Vídeos** no menu. Tutores e ONGs aprovadas podem publicar arquivos MP4 ou WebM de até 20 MB, com legenda opcional de até 200 caracteres; ONGs pendentes e adotantes não podem publicar. Os vídeos são armazenados pelo próprio Django e exibidos em cards verticais com rolagem magnética, reprodução automática sem som ao entrar na tela e controles nativos. Quem publicou e administradores podem excluir os vídeos. O recurso não envia conteúdo para o TikTok nem depende de serviços externos.

### Dados fictícios reutilizáveis

Para preparar contas, pets, imagens ilustrativas, uma solicitação de adoção pendente e um vídeo animado original para a seção **Vídeos**, rode na raiz do projeto:

```powershell
python manage.py seed_demo --confirm
```

O comando só funciona com `DEBUG=True`, exige a confirmação `--confirm` e pede uma senha sem exibi-la no terminal. Use uma senha fictícia, apenas para a demonstração. As contas são `demo.ong.aprovada@petsocial.test`, `demo.ong.pendente@petsocial.test` e `demo.adotante@petsocial.test`. O comando cria apenas registros ausentes; não apaga dados, não altera contas ou decisões existentes e não redefine senhas. Se alguma conta de demonstração já existir, use a senha já cadastrada.

### Roteiro para a prévia

Use contas e informações fictícias; não use senhas ou dados pessoais reais. Faça o ensaio antes da apresentação para evitar depender de cadastros ao vivo.

1. Inicie o WAMP e confirme que o Workbench está conectado ao banco `petsocial`. Na raiz do projeto, ative o ambiente virtual, aplique as migrations e inicie o Django:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   python manage.py migrate
   python manage.py runserver
   ```

2. Em outro terminal, execute `python manage.py seed_demo --confirm` e informe uma senha fictícia quando solicitado.
3. Entre com `demo.ong.pendente@petsocial.test` e confira que a conta pendente não consegue publicar.
4. Em outra janela, entre no Django Admin (`/admin/`) com a conta administrativa, abra **Usuários**, localize **ONG Amigos dos Animais (demonstração)** e altere **Status ONG** para **Aprovada**.
5. Volte à sessão da ONG, entre novamente se necessário e publique um pet fictício com uma imagem apropriada.
6. Para envolver a plateia, entre com `demo.adotante@petsocial.test`, abra **Desafio do Match** no menu e deixe o público escolher espécie, porte e idade. Revele os anúncios disponíveis que correspondem aos critérios e abra um pet pelo botão **Conhecer**.
7. Solicite a adoção do pet escolhido e volte à sessão da ONG para aprovar. Confira que o status aparece atualizado para as duas contas.

O seed também cria dois pets para a ONG já aprovada e uma solicitação pendente para a Mel, úteis para mostrar o feed sem cadastrar conteúdo ao vivo. Antes de apresentar, confirme que o servidor inicia sem erros, que o banco `petsocial` tem as tabelas e que as três contas de ensaio conseguem entrar. Não faça alterações manuais nas tabelas pelo Workbench; use a aplicação e o Django Admin.

## Testes

Os testes usam SQLite em memória e não precisam de um servidor MySQL:

```powershell
python manage.py test api --settings=config.test_settings
```

## Estrutura principal

- `api/`: modelos, rotas, autenticação e endpoints da aplicação
- `config/`: configurações e rotas do projeto Django
- `static/`: JavaScript e arquivos estáticos
- `media/`: imagens enviadas pelos usuários durante o desenvolvimento
- `manage.py`: comandos administrativos do Django

As migrations representam as entidades do PetSocial e criam as tabelas no MySQL. Para consultar a estrutura criada, execute `SHOW TABLES;` no Workbench após rodar `migrate`.
