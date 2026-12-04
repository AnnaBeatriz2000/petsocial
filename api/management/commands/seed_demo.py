from getpass import getpass
from pathlib import Path

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from api.models import Adocao, ImagemPet, Pet, Publicacao, Usuario, VideoPet
from api.validators import validar_cnpj


DEMO_VIDEO_CAPTION = "Conheça a Mel: uma nova chance começa com um encontro!"
DEMO_VIDEO_PATH = (
    Path(settings.BASE_DIR) / "static" / "videos" / "petsocial-demo.webm"
)

DEMO_USERS = (
    {
        "email": "demo.ong.aprovada@petsocial.test",
        "nome": "ONG Patas Felizes (demonstração)",
        "tipo_usuario": Usuario.TipoUsuario.ONG,
        "ong_razao_social": "ONG Patas Felizes - Demonstração",
        "ong_cnpj": "11222333000181",
        "ong_status": Usuario.StatusONG.APROVADA,
    },
    {
        "email": "demo.ong.pendente@petsocial.test",
        "nome": "ONG Amigos dos Animais (demonstração)",
        "tipo_usuario": Usuario.TipoUsuario.ONG,
        "ong_razao_social": "ONG Amigos dos Animais - Demonstração",
        "ong_cnpj": "12ABC34501DE35",
        "ong_status": Usuario.StatusONG.PENDENTE,
    },
    {
        "email": "demo.adotante@petsocial.test",
        "nome": "Alex Adotante (demonstração)",
        "tipo_usuario": Usuario.TipoUsuario.ADOTANTE,
    },
)

DEMO_PETS = (
    {
        "nome": "Mel",
        "especie": Pet.Especie.CAO,
        "raca": "Vira-lata",
        "idade": "2 anos",
        "porte": Pet.Porte.MEDIO,
        "descricao": "Carinhosa e brincalhona. Procura uma família para chamar de sua.",
        "color": "#f4a261",
        "details": "dog",
    },
    {
        "nome": "Nino",
        "especie": Pet.Especie.GATO,
        "raca": "Vira-lata",
        "idade": "1 ano",
        "porte": Pet.Porte.PEQUENO,
        "descricao": "Curioso e tranquilo. Gosta de descansar perto das pessoas.",
        "color": "#7b8cde",
        "details": "cat",
    },
)


def _demo_svg(color, details):
    if details == "dog":
        animal = (
            '<circle cx="100" cy="106" r="44" fill="#fff3e0"/>'
            '<path d="M66 80 54 48 88 64M134 80 146 48 112 64" '
            'fill="#8d5524"/>'
            '<circle cx="84" cy="103" r="4"/><circle cx="116" cy="103" r="4"/>'
            '<path d="M94 118q6 6 12 0" fill="none" stroke="#333" '
            'stroke-width="4" stroke-linecap="round"/>'
        )
    else:
        animal = (
            '<circle cx="100" cy="108" r="42" fill="#fff3e0"/>'
            '<path d="M66 82 62 48 90 67M134 82 138 48 110 67" '
            'fill="#555"/>'
            '<circle cx="84" cy="104" r="4"/><circle cx="116" cy="104" r="4"/>'
            '<path d="M95 117h10l-5 5z"/>'
        )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200" '
        'viewBox="0 0 200 200">'
        f'<rect width="200" height="200" rx="24" fill="{color}"/>'
        '<circle cx="100" cy="100" r="74" fill="#ffffff" opacity=".25"/>'
        f'{animal}'
        '<text x="100" y="176" text-anchor="middle" font-family="sans-serif" '
        'font-size="13" fill="#ffffff">PetSocial • demonstração</text>'
        '</svg>'
    )


class Command(BaseCommand):
    help = "Cria contas, anúncios e um vídeo fictícios para demonstração."

    def add_arguments(self, parser):
        parser.add_argument(
            "--confirm",
            action="store_true",
            help="Confirma a criação de dados fictícios no banco configurado.",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Este comando só pode ser executado com DEBUG=True."
            )
        if not options["confirm"]:
            raise CommandError(
                "Nenhum dado foi criado. Execute novamente com --confirm "
                "para adicionar os dados fictícios."
            )

        self._validate_demo_cnpjs()
        existing_users = {}
        missing_users = []
        for user_data in DEMO_USERS:
            user = Usuario.objects.filter(email=user_data["email"]).first()
            if user is None:
                missing_users.append(user_data)
                continue
            self._validate_existing_user(user, user_data)
            existing_users[user_data["email"]] = user

        password = None
        if missing_users:
            password = getpass("Senha para as novas contas de demonstração: ")
            confirmation = getpass("Confirme a senha: ")
            if not password or password != confirmation:
                raise CommandError("As senhas estão vazias ou não coincidem.")
            for user_data in missing_users:
                candidate = Usuario(
                    email=user_data["email"],
                    nome=user_data["nome"],
                )
                try:
                    validate_password(password, candidate)
                except ValidationError as error:
                    raise CommandError(
                        "A senha não atende aos requisitos: "
                        + " ".join(error.messages)
                    ) from error

        with transaction.atomic():
            users = dict(existing_users)
            for user_data in missing_users:
                user = Usuario.objects.create_user(
                    email=user_data["email"],
                    nome=user_data["nome"],
                    password=password,
                    tipo_usuario=user_data["tipo_usuario"],
                    ong_razao_social=user_data.get("ong_razao_social", ""),
                    ong_cnpj=user_data.get("ong_cnpj"),
                    ong_status=user_data.get(
                        "ong_status", Usuario.StatusONG.NAO_SOLICITADA
                    ),
                )
                users[user.email] = user
                self.stdout.write(f"Conta criada: {user.email}")

            approved_ong = users["demo.ong.aprovada@petsocial.test"]
            adopter = users["demo.adotante@petsocial.test"]
            pets = []
            for pet_data in DEMO_PETS:
                pet, created = Pet.objects.get_or_create(
                    usuario=approved_ong,
                    nome=pet_data["nome"],
                    defaults={
                        key: value
                        for key, value in pet_data.items()
                        if key not in {"color", "details"}
                    },
                )
                pets.append(pet)
                Publicacao.objects.get_or_create(
                    pet=pet,
                    defaults={
                        "usuario": approved_ong,
                        "conteudo": pet.descricao,
                    },
                )
                if not pet.imagens.exists():
                    image = ContentFile(
                        _demo_svg(pet_data["color"], pet_data["details"]).encode(
                            "utf-8"
                        ),
                        name=f"demo-{pet.nome.lower()}.svg",
                    )
                    ImagemPet.objects.create(
                        pet=pet,
                        url_imagem=image,
                        descricao=f"Ilustração de {pet.nome} para demonstração.",
                    )
                if created:
                    self.stdout.write(f"Pet criado: {pet.nome}")

            adoption, created = Adocao.objects.get_or_create(
                pet=pets[0],
                adotante=adopter,
                defaults={
                    "observacoes": (
                        "Tenho tempo e espaço para cuidar da Mel."
                    ),
                    "status": Adocao.Status.SOLICITADA,
                },
            )
            if created:
                self.stdout.write(
                    f"Solicitação de adoção criada: {adoption.pet.nome} "
                    f"({adoption.get_status_display()})."
                )

            demo_video, video_created = VideoPet.objects.get_or_create(
                usuario=approved_ong,
                arquivo="videos/petsocial-demo.webm",
                defaults={
                    "arquivo": ContentFile(
                        DEMO_VIDEO_PATH.read_bytes(),
                        name=DEMO_VIDEO_PATH.name,
                    ),
                    "legenda": DEMO_VIDEO_CAPTION,
                },
            )
            if video_created:
                self.stdout.write(
                    f"Vídeo demonstrativo criado: {demo_video.legenda}"
                )

        self.stdout.write(
            self.style.SUCCESS(
                "Dados de demonstração prontos. A senha informada vale apenas "
                "para as contas criadas nesta execução."
            )
        )
        self.stdout.write(
            "Contas: demo.ong.aprovada@petsocial.test, "
            "demo.ong.pendente@petsocial.test e "
            "demo.adotante@petsocial.test"
        )
        self.stdout.write(
            "A repetição não duplica registros nem altera contas ou estados "
            "já existentes."
        )

    @staticmethod
    def _validate_demo_cnpjs():
        for user_data in DEMO_USERS:
            cnpj = user_data.get("ong_cnpj")
            if cnpj and not validar_cnpj(cnpj):
                raise CommandError(
                    f"O CNPJ fictício configurado para {user_data['email']} "
                    "não é válido."
                )

    @staticmethod
    def _validate_existing_user(user, expected):
        matches = user.tipo_usuario == expected["tipo_usuario"]
        if expected["tipo_usuario"] == Usuario.TipoUsuario.ONG:
            matches = matches and (
                user.ong_razao_social == expected["ong_razao_social"]
                and user.ong_cnpj == expected["ong_cnpj"]
            )
        else:
            matches = matches and (
                user.ong_status == Usuario.StatusONG.NAO_SOLICITADA
            )
        if not matches:
            raise CommandError(
                f"O e-mail reservado {expected['email']} já existe com dados "
                "diferentes. Nenhuma conta foi alterada."
            )
