from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from .validators import normalizar_cnpj, validar_cnpj


class UsuarioManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, nome, password=None, **extra_fields):
        if not email:
            raise ValueError("O e-mail é obrigatório.")
        if not nome:
            raise ValueError("O nome é obrigatório.")
        user = self.model(
            email=self.normalize_email(email),
            nome=nome,
            **extra_fields,
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, nome, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("tipo_usuario", Usuario.TipoUsuario.ONG)
        if not extra_fields["is_staff"]:
            raise ValueError("Um superusuário precisa ter is_staff=True.")
        if not extra_fields["is_superuser"]:
            raise ValueError("Um superusuário precisa ter is_superuser=True.")
        return self.create_user(email, nome, password, **extra_fields)


class Usuario(AbstractBaseUser, PermissionsMixin):
    class TipoUsuario(models.TextChoices):
        ADOTANTE = "adotante", "Adotante"
        TUTOR = "tutor", "Tutor"
        ONG = "ong", "ONG"

    class StatusONG(models.TextChoices):
        NAO_SOLICITADA = "nao_solicitada", "Não solicitada"
        PENDENTE = "pendente", "Pendente"
        APROVADA = "aprovada", "Aprovada"
        REJEITADA = "rejeitada", "Rejeitada"

    id_usuario = models.BigAutoField(primary_key=True)
    nome = models.CharField(max_length=120)
    email = models.EmailField(max_length=191, unique=True)
    tipo_usuario = models.CharField(
        max_length=30,
        choices=TipoUsuario.choices,
        default=TipoUsuario.ADOTANTE,
    )
    ong_razao_social = models.CharField(max_length=180, blank=True)
    ong_cnpj = models.CharField(max_length=14, blank=True, null=True, unique=True)
    ong_status = models.CharField(
        max_length=20,
        choices=StatusONG.choices,
        default=StatusONG.NAO_SOLICITADA,
    )
    ong_motivo_rejeicao = models.TextField(blank=True)
    ong_revisado_em = models.DateTimeField(blank=True, null=True)
    ong_revisado_por = models.ForeignKey(
        "self",
        related_name="revisoes_ong",
        blank=True,
        null=True,
        on_delete=models.SET_NULL,
    )
    telefone = models.CharField(max_length=30, blank=True)
    bio = models.TextField(blank=True)
    foto_perfil = models.FileField(upload_to="perfis/", blank=True)
    data_cadastro = models.DateTimeField(default=timezone.now)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    objects = UsuarioManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["nome"]

    class Meta:
        db_table = "usuarios"
        ordering = ["nome", "id_usuario"]

    def __str__(self):
        return self.email

    @property
    def ong_aprovada(self):
        return (
            self.tipo_usuario == self.TipoUsuario.ONG
            and self.ong_status == self.StatusONG.APROVADA
        )

    def clean(self):
        super().clean()
        errors = {}
        self.ong_cnpj = normalizar_cnpj(self.ong_cnpj) or None

        if self.ong_cnpj and not validar_cnpj(self.ong_cnpj):
            errors["ong_cnpj"] = "Informe um CNPJ válido."
        if self.tipo_usuario == self.TipoUsuario.ONG:
            if self.ong_status == self.StatusONG.APROVADA:
                if not self.ong_razao_social.strip():
                    errors["ong_razao_social"] = (
                        "A razão social é obrigatória para aprovar uma ONG."
                    )
                if not self.ong_cnpj or not validar_cnpj(self.ong_cnpj):
                    errors["ong_cnpj"] = (
                        "Um CNPJ válido é obrigatório para aprovar uma ONG."
                    )
            if (
                self.ong_status == self.StatusONG.REJEITADA
                and not self.ong_motivo_rejeicao.strip()
            ):
                errors["ong_motivo_rejeicao"] = (
                    "Informe o motivo da rejeição."
                )
        elif self.ong_status != self.StatusONG.NAO_SOLICITADA:
            errors["ong_status"] = (
                "Somente contas de ONG podem ter uma solicitação de aprovação."
            )

        if errors:
            raise ValidationError(errors)


class Pet(models.Model):
    class Especie(models.TextChoices):
        CAO = "cao", "Cão"
        GATO = "gato", "Gato"
        OUTRO = "outro", "Outro"

    class StatusAdocao(models.TextChoices):
        DISPONIVEL = "disponivel", "Disponível"
        EM_PROCESSO = "em-processo", "Em processo"
        ADOTADO = "adotado", "Adotado"

    class Porte(models.TextChoices):
        PEQUENO = "Pequeno", "Pequeno"
        MEDIO = "Médio", "Médio"
        GRANDE = "Grande", "Grande"

    id_pet = models.BigAutoField(primary_key=True)
    usuario = models.ForeignKey(
        Usuario,
        db_column="id_usuario",
        related_name="pets",
        on_delete=models.CASCADE,
    )
    nome = models.CharField(max_length=100)
    especie = models.CharField(
        max_length=60,
        choices=Especie.choices,
        default=Especie.CAO,
    )
    raca = models.CharField(max_length=100, blank=True)
    idade = models.CharField(max_length=30, blank=True)
    porte = models.CharField(max_length=30, choices=Porte.choices, blank=True)
    descricao = models.TextField()
    status_adocao = models.CharField(
        max_length=30,
        choices=StatusAdocao.choices,
        default=StatusAdocao.DISPONIVEL,
    )
    data_cadastro = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "pets"
        ordering = ["-data_cadastro", "-id_pet"]

    def __str__(self):
        return self.nome


class Publicacao(models.Model):
    id_publicacao = models.BigAutoField(primary_key=True)
    usuario = models.ForeignKey(
        Usuario,
        db_column="id_usuario",
        related_name="publicacoes",
        on_delete=models.CASCADE,
    )
    pet = models.OneToOneField(
        Pet,
        db_column="id_pet",
        related_name="publicacao",
        on_delete=models.CASCADE,
    )
    conteudo = models.TextField()
    data_publicacao = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "publicacoes"
        ordering = ["-data_publicacao", "-id_publicacao"]


class Comentario(models.Model):
    id_comentario = models.BigAutoField(primary_key=True)
    publicacao = models.ForeignKey(
        Publicacao,
        db_column="id_publicacao",
        related_name="comentarios",
        on_delete=models.CASCADE,
    )
    usuario = models.ForeignKey(
        Usuario,
        db_column="id_usuario",
        related_name="comentarios",
        on_delete=models.CASCADE,
    )
    comentario = models.TextField()
    data_comentario = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "comentarios"
        ordering = ["data_comentario", "id_comentario"]


class Curtida(models.Model):
    id_curtida = models.BigAutoField(primary_key=True)
    publicacao = models.ForeignKey(
        Publicacao,
        db_column="id_publicacao",
        related_name="curtidas",
        on_delete=models.CASCADE,
    )
    usuario = models.ForeignKey(
        Usuario,
        db_column="id_usuario",
        related_name="curtidas",
        on_delete=models.CASCADE,
    )
    data_curtida = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "curtidas"
        constraints = [
            models.UniqueConstraint(
                fields=["publicacao", "usuario"],
                name="uq_curtida_publicacao_usuario",
            )
        ]


class Adocao(models.Model):
    class Status(models.TextChoices):
        SOLICITADA = "solicitada", "Solicitada"
        APROVADA = "aprovada", "Aprovada"
        CONCLUIDA = "concluida", "Concluída"
        RECUSADA = "recusada", "Recusada"
        CANCELADA = "cancelada", "Cancelada pelo solicitante"

    id_adocao = models.BigAutoField(primary_key=True)
    pet = models.ForeignKey(
        Pet,
        db_column="id_pet",
        related_name="adocoes",
        on_delete=models.PROTECT,
    )
    adotante = models.ForeignKey(
        Usuario,
        db_column="id_adotante",
        related_name="adocoes",
        on_delete=models.CASCADE,
    )
    data_adocao = models.DateTimeField(default=timezone.now)
    observacoes = models.TextField(blank=True)
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.SOLICITADA,
    )

    class Meta:
        db_table = "adocoes"
        ordering = ["-data_adocao", "-id_adocao"]


class DenunciaAnuncio(models.Model):
    class Motivo(models.TextChoices):
        INFORMACOES_FALSAS = "informacoes_falsas", "Informações falsas"
        CONTEUDO_INADEQUADO = "conteudo_inadequado", "Conteúdo inadequado"
        POSSIVEL_GOLPE = "possivel_golpe", "Possível golpe"
        DUPLICADO = "duplicado", "Anúncio duplicado"
        OUTRO = "outro", "Outro"

    class Status(models.TextChoices):
        PENDENTE = "pendente", "Pendente"
        RESOLVIDA = "resolvida", "Ação tomada"
        DESCARTADA = "descartada", "Sem ação"

    pet = models.ForeignKey(
        Pet,
        null=True,
        blank=True,
        related_name="denuncias",
        on_delete=models.SET_NULL,
    )
    anuncio_titulo = models.CharField(max_length=100)
    denunciante = models.ForeignKey(
        Usuario,
        related_name="denuncias_anuncios",
        on_delete=models.CASCADE,
    )
    motivo = models.CharField(max_length=30, choices=Motivo.choices)
    detalhes = models.CharField(max_length=1000, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDENTE,
    )
    nota_revisao = models.CharField(max_length=1000, blank=True)
    revisado_por = models.ForeignKey(
        Usuario,
        null=True,
        blank=True,
        related_name="denuncias_revisadas",
        on_delete=models.SET_NULL,
    )
    criada_em = models.DateTimeField(default=timezone.now)
    revisada_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["status", "-criada_em", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["pet", "denunciante"],
                name="uq_denuncia_pet_denunciante",
            )
        ]


class Mensagem(models.Model):
    id_mensagem = models.BigAutoField(primary_key=True)
    remetente = models.ForeignKey(
        Usuario,
        db_column="id_remetente",
        related_name="mensagens_enviadas",
        on_delete=models.CASCADE,
    )
    destinatario = models.ForeignKey(
        Usuario,
        db_column="id_destinatario",
        related_name="mensagens_recebidas",
        on_delete=models.CASCADE,
    )
    mensagem = models.TextField()
    data_envio = models.DateTimeField(default=timezone.now)
    lida = models.BooleanField(default=False)

    class Meta:
        db_table = "mensagens"
        ordering = ["data_envio", "id_mensagem"]


class Seguidor(models.Model):
    id_seguidor = models.BigAutoField(primary_key=True)
    usuario = models.ForeignKey(
        Usuario,
        db_column="id_usuario",
        related_name="seguindo",
        on_delete=models.CASCADE,
    )
    usuario_seguido = models.ForeignKey(
        Usuario,
        db_column="id_usuario_seguido",
        related_name="seguidores",
        on_delete=models.CASCADE,
    )
    data_seguimento = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "seguidores"
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "usuario_seguido"],
                name="uq_seguidor_usuario_seguido",
            ),
            models.CheckConstraint(
                condition=~models.Q(usuario=models.F("usuario_seguido")),
                name="ck_seguidor_nao_self",
            ),
        ]


class ImagemPet(models.Model):
    id_imagem = models.BigAutoField(primary_key=True)
    pet = models.ForeignKey(
        Pet,
        db_column="id_pet",
        related_name="imagens",
        on_delete=models.CASCADE,
    )
    url_imagem = models.FileField(upload_to="pets/")
    descricao = models.TextField(blank=True)
    data_upload = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "imagens_pet"
        ordering = ["-data_upload", "-id_imagem"]


class Notificacao(models.Model):
    id_notificacao = models.BigAutoField(primary_key=True)
    usuario = models.ForeignKey(
        Usuario,
        db_column="id_usuario",
        related_name="notificacoes",
        on_delete=models.CASCADE,
    )
    titulo = models.CharField(max_length=150)
    mensagem = models.TextField()
    lida = models.BooleanField(default=False)
    data_notificacao = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "notificacoes"
        ordering = ["-data_notificacao", "-id_notificacao"]


class StoryMoment(models.Model):
    id_story = models.BigAutoField(primary_key=True)
    usuario = models.ForeignKey(
        Usuario,
        related_name="stories",
        on_delete=models.CASCADE,
    )
    nome_pet = models.CharField(max_length=100)
    imagem = models.FileField(upload_to="stories/")
    data_criacao = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "stories_pet"
        ordering = ["-data_criacao", "-id_story"]


class VideoPet(models.Model):
    id_video = models.BigAutoField(primary_key=True)
    usuario = models.ForeignKey(
        Usuario,
        related_name="videos",
        on_delete=models.CASCADE,
    )
    arquivo = models.FileField(upload_to="videos/", max_length=255)
    legenda = models.CharField(max_length=200, blank=True)
    data_publicacao = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "videos_pet"
        ordering = ["-data_publicacao", "-id_video"]


class HistoriaSucesso(models.Model):
    id_historia = models.BigAutoField(primary_key=True)
    usuario = models.ForeignKey(
        Usuario,
        related_name="historias",
        on_delete=models.CASCADE,
    )
    nome_pet = models.CharField(max_length=100)
    tipo = models.CharField(max_length=30)
    descricao = models.TextField()
    foto_antes = models.FileField(upload_to="historias/antes/")
    foto_depois = models.FileField(upload_to="historias/depois/")
    data_publicacao = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "historias_sucesso"
        ordering = ["-data_publicacao", "-id_historia"]


class CurtidaHistoria(models.Model):
    id_curtida = models.BigAutoField(primary_key=True)
    historia = models.ForeignKey(
        HistoriaSucesso,
        related_name="curtidas",
        on_delete=models.CASCADE,
    )
    usuario = models.ForeignKey(
        Usuario,
        related_name="curtidas_historias",
        on_delete=models.CASCADE,
    )
    data_curtida = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "curtidas_historias"
        constraints = [
            models.UniqueConstraint(
                fields=["historia", "usuario"],
                name="uq_curtida_historia_usuario",
            )
        ]
