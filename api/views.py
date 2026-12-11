import json
import logging
import smtplib
import warnings
from io import BytesIO
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods
from PIL import Image, ImageOps, UnidentifiedImageError

from .models import (
    Adocao,
    Comentario,
    Curtida,
    CurtidaHistoria,
    DenunciaAnuncio,
    HistoriaSucesso,
    ImagemPet,
    Mensagem,
    Notificacao,
    Pet,
    Publicacao,
    Seguidor,
    StoryMoment,
    Usuario,
    VideoPet,
)
from .validators import normalizar_cnpj, validar_cnpj


logger = logging.getLogger(__name__)

PAGE_NAMES = {
    "assistant",
    "historias",
    "index",
    "landing",
    "ongs",
}
MAX_IMAGE_SIZE = 800_000
IMAGE_FORMATS = {
    ".jpg": ("image/jpeg", "JPEG"),
    ".jpeg": ("image/jpeg", "JPEG"),
    ".png": ("image/png", "PNG"),
}
MAX_VIDEO_SIZE = 20 * 1024 * 1024
VIDEO_FORMATS = {
    ".mp4": ("video/mp4", b"ftyp"),
    ".webm": ("video/webm", b"\x1a\x45\xdf\xa3"),
}


@ensure_csrf_cookie
def home(request):
    return render(request, "index.html")


@ensure_csrf_cookie
def html_page(request, page):
    if page == "login":
        login_url = "/?login=1"
        if request.GET.get("tipo") == Usuario.TipoUsuario.ONG:
            login_url += "&tipo=ong"
        return HttpResponseRedirect(login_url)
    if page == "petsocial":
        return HttpResponseRedirect("/")
    if page == "chat":
        return HttpResponseRedirect("/?chat=1")
    if page not in PAGE_NAMES:
        return JsonResponse({"error": "Página não encontrada."}, status=404)
    return render(request, f"{page}.html")


def _error(message, status=400):
    return JsonResponse({"error": message}, status=status)


def _can_manage_pets(user):
    return user.is_staff or user.tipo_usuario == Usuario.TipoUsuario.TUTOR or (
        user.tipo_usuario == Usuario.TipoUsuario.ONG and user.ong_aprovada
    )


def _body(request):
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def _public_user(request, user):
    foto = request.build_absolute_uri(user.foto_perfil.url) if user.foto_perfil else ""
    return {
        "id": user.pk,
        "nome": user.nome,
        "email": user.email,
        "tipo": user.tipo_usuario,
        "ong_aprovada": user.ong_aprovada,
        "ong_status": user.ong_status,
        "ong_razao_social": user.ong_razao_social,
        "ong_cnpj": user.ong_cnpj or "",
        "ong_motivo_rejeicao": user.ong_motivo_rejeicao,
        "bio": user.bio,
        "foto": foto,
        "is_staff": user.is_staff,
    }


def _pet_data(request, pet, viewer=None):
    image = pet.imagens.first()
    photo_url = (
        request.build_absolute_uri(image.url_imagem.url)
        if image and image.url_imagem
        else ""
    )
    try:
        publication = pet.publicacao
    except Publicacao.DoesNotExist:
        publication = None

    likes = []
    if publication:
        likes = list(
            publication.curtidas.values_list("usuario_id", flat=True)
        )
    adoption_status = ""
    if viewer and viewer.is_authenticated:
        adoption = (
            pet.adocoes.filter(adotante=viewer)
            .exclude(status=Adocao.Status.RECUSADA)
            .first()
        )
        if adoption:
            adoption_status = adoption.status

    return {
        "id": pet.pk,
        "publicationId": publication.pk if publication else None,
        "nome": pet.nome,
        "desc": pet.descricao,
        "especie": pet.especie,
        "idade": pet.idade,
        "porte": pet.porte,
        "statusAdocao": pet.status_adocao,
        "adotado": pet.status_adocao == Pet.StatusAdocao.ADOTADO,
        "tutorId": pet.usuario_id,
        "tutorNome": pet.usuario.nome,
        "tutorBio": pet.usuario.bio,
        "tutorFoto": (
            request.build_absolute_uri(pet.usuario.foto_perfil.url)
            if pet.usuario.foto_perfil
            else ""
        ),
        "foto": photo_url,
        "likes": likes,
        "likedByMe": viewer is not None and viewer.pk in likes,
        "myAdoptionStatus": adoption_status,
    }


def _image_error(upload):
    if upload is None:
        return "Selecione uma imagem."
    if upload.size > MAX_IMAGE_SIZE:
        return "A imagem deve ter no máximo 800 KB."
    image_format = IMAGE_FORMATS.get(Path(upload.name).suffix.lower())
    if image_format is None or upload.content_type != image_format[0]:
        return "Envie uma imagem JPEG ou PNG válida."

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(upload) as image:
                image.verify()
            upload.seek(0)
            with Image.open(upload) as image:
                if image.format != image_format[1]:
                    return "O formato da imagem não corresponde ao arquivo enviado."
                normalized = ImageOps.exif_transpose(image)
                if image.format == "JPEG" and normalized.mode != "RGB":
                    normalized = normalized.convert("RGB")
                output = BytesIO()
                normalized.save(output, format=image.format, optimize=True)
    except (Image.DecompressionBombError, Image.DecompressionBombWarning, OSError, UnidentifiedImageError):
        return "Envie uma imagem JPEG ou PNG válida."

    upload.file = ContentFile(output.getvalue())
    upload.size = upload.file.size
    return None


def _video_error(upload):
    if upload is None:
        return "Selecione um vídeo."
    if upload.size > MAX_VIDEO_SIZE:
        return "O vídeo deve ter no máximo 20 MB."

    extension = Path(upload.name).suffix.lower()
    video_format = VIDEO_FORMATS.get(extension)
    if video_format is None:
        return "Envie um vídeo MP4 ou WebM."

    content_type, signature = video_format
    if upload.content_type not in {content_type, "application/octet-stream"}:
        return "O formato do vídeo não corresponde ao arquivo enviado."

    header = upload.read(12)
    upload.seek(0)
    has_signature = (
        signature in header[4:12]
        if extension == ".mp4"
        else header.startswith(signature)
    )
    if not has_signature:
        return "O arquivo enviado não parece ser um vídeo válido."
    return None


@require_http_methods(["GET"])
def current_session(request):
    user = request.user
    return JsonResponse(
        {"user": _public_user(request, user) if user.is_authenticated else None}
    )


@require_http_methods(["POST"])
def register(request):
    payload = _body(request)
    if payload is None:
        return _error("Envie os dados da conta em JSON.")

    nome = str(payload.get("nome", "")).strip()
    email = str(payload.get("email", "")).strip().lower()
    password = str(payload.get("password", ""))
    tipo = str(payload.get("tipo", Usuario.TipoUsuario.ADOTANTE))
    if not nome or not email or not password:
        return _error("Nome, e-mail e senha são obrigatórios.")
    if tipo not in Usuario.TipoUsuario.values:
        return _error("Tipo de conta inválido.")
    ong_fields = {}
    ong_cnpj = None
    if tipo == Usuario.TipoUsuario.ONG:
        razao_social = str(payload.get("ong_razao_social", "")).strip()
        ong_cnpj = normalizar_cnpj(payload.get("ong_cnpj", ""))
        if not razao_social or not ong_cnpj:
            return _error("Razão social e CNPJ são obrigatórios para uma conta de ONG.")
        if not validar_cnpj(ong_cnpj):
            return _error("Informe um CNPJ válido.")
        if Usuario.objects.filter(ong_cnpj=ong_cnpj).exists():
            return _error("Este CNPJ já possui uma solicitação ou conta de ONG.", 409)
        ong_fields = {
            "ong_razao_social": razao_social,
            "ong_cnpj": ong_cnpj,
            "ong_status": Usuario.StatusONG.PENDENTE,
        }
    try:
        validate_password(password)
    except ValidationError as error:
        return _error(" ".join(error.messages))
    if Usuario.objects.filter(email__iexact=email).exists():
        return _error("Já existe uma conta com este e-mail.", 409)

    try:
        with transaction.atomic():
            user = Usuario.objects.create_user(
                email=email,
                nome=nome,
                password=password,
                tipo_usuario=tipo,
                bio=(
                    "Tutor de pets 🐶"
                    if tipo == Usuario.TipoUsuario.TUTOR
                    else "Buscando um pet ❤️"
                ),
                **ong_fields,
            )
    except IntegrityError:
        if Usuario.objects.filter(email__iexact=email).exists():
            return _error("Já existe uma conta com este e-mail.", 409)
        if ong_cnpj and Usuario.objects.filter(ong_cnpj=ong_cnpj).exists():
            return _error("Este CNPJ já possui uma solicitação ou conta de ONG.", 409)
        return _error("Já existe uma conta com este e-mail.", 409)

    login(request, user)
    return JsonResponse({"user": _public_user(request, user)}, status=201)


@require_http_methods(["POST"])
def sign_in(request):
    payload = _body(request)
    if payload is None:
        return _error("Envie e-mail e senha em JSON.")
    email = str(payload.get("email", "")).strip().lower()
    password = str(payload.get("password", ""))
    user = authenticate(request, username=email, password=password)
    if user is None:
        return _error("E-mail ou senha incorretos.", 401)
    login(request, user)
    return JsonResponse({"user": _public_user(request, user)})


@require_http_methods(["POST"])
def sign_out(request):
    logout(request)
    return JsonResponse({"ok": True})


@require_http_methods(["POST"])
def request_password_reset(request):
    payload = _body(request)
    if payload is None:
        return _error("Envie o e-mail da conta em JSON.")

    email = str(payload.get("email", "")).strip().lower()
    if email:
        user = Usuario.objects.filter(email__iexact=email, is_active=True).first()
        if user:
            uid = urlsafe_base64_encode(str(user.pk).encode())
            token = default_token_generator.make_token(user)
            reset_path = "/?" + urlencode(
                {"reset": "1", "uid": uid, "token": token}
            )
            reset_url = request.build_absolute_uri(reset_path)
            try:
                sent = send_mail(
                    subject="Redefinição de senha do PetSocial",
                    message=(
                        f"Olá, {user.nome}.\n\n"
                        "Recebemos um pedido para redefinir a senha da sua conta. "
                        "Use o link abaixo em até "
                        f"{settings.PASSWORD_RESET_TIMEOUT // 60} minutos:\n\n"
                        f"{reset_url}\n\n"
                        "Se você não pediu a redefinição, ignore esta mensagem."
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    fail_silently=False,
                )
                if sent != 1:
                    logger.error(
                        "Password reset email was not sent for user id %s.",
                        user.pk,
                    )
            except (OSError, smtplib.SMTPException, ValueError):
                logger.exception(
                    "Could not send password reset email for user id %s.",
                    user.pk,
                )

    return JsonResponse(
        {
            "message": (
                "Se o e-mail estiver cadastrado, enviaremos um link para "
                "redefinir a senha."
            )
        },
        status=202,
    )


@require_http_methods(["POST"])
def confirm_password_reset(request):
    payload = _body(request)
    if payload is None:
        return _error("Envie os dados de redefinição em JSON.")

    uid = str(payload.get("uid", "")).strip()
    token = str(payload.get("token", "")).strip()
    password = str(payload.get("password", ""))
    if not uid or not token or not password:
        return _error("O link ou a nova senha está incompleto.")

    try:
        user_id = int(force_str(urlsafe_base64_decode(uid)))
    except (TypeError, ValueError, OverflowError):
        return _error("O link de redefinição é inválido ou expirou.", 400)

    with transaction.atomic():
        user = (
            Usuario.objects.select_for_update()
            .filter(pk=user_id, is_active=True)
            .first()
        )
        if not user or not default_token_generator.check_token(user, token):
            return _error("O link de redefinição é inválido ou expirou.", 400)
        try:
            validate_password(password, user)
        except ValidationError as error:
            return _error(" ".join(error.messages))
        user.set_password(password)
        user.save(update_fields=["password"])

    return JsonResponse({"message": "Sua senha foi redefinida com sucesso."})


@require_http_methods(["GET", "POST"])
def pets(request):
    if request.method == "GET":
        records = (
            Pet.objects.select_related("usuario")
            .prefetch_related("imagens", "publicacao__curtidas")
            .all()
        )
        return JsonResponse(
            {"pets": [_pet_data(request, pet, request.user) for pet in records]}
        )

    if not request.user.is_authenticated:
        return _error("Entre na sua conta para publicar um pet.", 401)
    if not _can_manage_pets(request.user):
        return _error("Somente tutores e ONGs aprovadas podem publicar pets.", 403)

    upload = request.FILES.get("foto")
    if error := _image_error(upload):
        return _error(error)
    nome = request.POST.get("nome", "").strip()
    descricao = request.POST.get("descricao", "").strip()
    especie = request.POST.get("especie", Pet.Especie.CAO)
    idade = request.POST.get("idade", "").strip()
    porte = request.POST.get("porte", "").strip()
    if not nome or not descricao:
        return _error("Nome e descrição do pet são obrigatórios.")
    if especie not in Pet.Especie.values:
        return _error("Espécie inválida.")
    if porte and porte not in Pet.Porte.values:
        return _error("Porte inválido.")

    with transaction.atomic():
        pet = Pet.objects.create(
            usuario=request.user,
            nome=nome,
            descricao=descricao,
            especie=especie,
            idade=idade,
            porte=porte,
        )
        ImagemPet.objects.create(pet=pet, url_imagem=upload)
        Publicacao.objects.create(
            usuario=request.user,
            pet=pet,
            conteudo=descricao,
        )
    pet = (
        Pet.objects.select_related("usuario")
        .prefetch_related("imagens", "publicacao__curtidas")
        .get(pk=pet.pk)
    )
    return JsonResponse(
        {"pet": _pet_data(request, pet, request.user)},
        status=201,
    )


@require_http_methods(["DELETE"])
def delete_pet(request, pet_id):
    if not request.user.is_authenticated:
        return _error("Entre na sua conta para remover um anúncio.", 401)
    pet = get_object_or_404(Pet, pk=pet_id)
    if not request.user.is_staff and not _can_manage_pets(request.user):
        return _error("Somente tutores e ONGs aprovadas podem gerenciar pets.", 403)
    if pet.usuario_id != request.user.pk and not request.user.is_staff:
        return _error("Você não pode remover este anúncio.", 403)
    pet.delete()
    return JsonResponse({"ok": True})


@require_http_methods(["POST"])
def update_pet_status(request, pet_id):
    if not request.user.is_authenticated:
        return _error("Entre na sua conta para alterar o anúncio.", 401)
    pet = get_object_or_404(Pet, pk=pet_id)
    if not request.user.is_staff and not _can_manage_pets(request.user):
        return _error("Somente tutores e ONGs aprovadas podem gerenciar pets.", 403)
    if pet.usuario_id != request.user.pk and not request.user.is_staff:
        return _error("Somente o tutor ou um administrador pode alterar o status.", 403)
    payload = _body(request)
    if payload is None:
        return _error("Envie o status em JSON.")
    status = str(payload.get("status", ""))
    if status not in Pet.StatusAdocao.values:
        return _error("Status de adoção inválido.")
    pet.status_adocao = status
    pet.save(update_fields=["status_adocao"])
    return JsonResponse({"statusAdocao": pet.status_adocao})


@require_http_methods(["POST"])
def toggle_pet_like(request, pet_id):
    if not request.user.is_authenticated:
        return _error("Entre na sua conta para curtir um pet.", 401)
    pet = get_object_or_404(Pet, pk=pet_id)
    publication = get_object_or_404(Publicacao, pet=pet)
    like, created = Curtida.objects.get_or_create(
        publicacao=publication,
        usuario=request.user,
    )
    if not created:
        like.delete()
    liked = created
    return JsonResponse(
        {
            "liked": liked,
            "likes": publication.curtidas.count(),
            "userIds": list(
                publication.curtidas.values_list("usuario_id", flat=True)
            ),
        }
    )


@require_http_methods(["POST"])
def request_adoption(request, pet_id):
    if not request.user.is_authenticated:
        return _error("Entre na sua conta para solicitar uma adoção.", 401)
    pet = get_object_or_404(Pet, pk=pet_id)
    if pet.usuario_id == request.user.pk:
        return _error("Você não pode solicitar a adoção do seu próprio pet.", 400)
    if pet.status_adocao != Pet.StatusAdocao.DISPONIVEL:
        return _error("Este pet não está disponível para adoção.", 409)

    existing = Adocao.objects.filter(
        pet=pet,
        adotante=request.user,
        status__in=[Adocao.Status.SOLICITADA, Adocao.Status.APROVADA],
    ).first()
    if existing:
        return _error("Você já solicitou a adoção deste pet.", 409)

    payload = _body(request) or {}
    observacoes = str(payload.get("observacoes", "")).strip()
    with transaction.atomic():
        adoption = Adocao.objects.create(
            pet=pet,
            adotante=request.user,
            observacoes=observacoes,
        )
        Mensagem.objects.create(
            remetente=request.user,
            destinatario=pet.usuario,
            mensagem=f"Quero adotar {pet.nome}!",
        )
        Notificacao.objects.create(
            usuario=pet.usuario,
            titulo="Nova solicitação de adoção",
            mensagem=f"{request.user.nome} demonstrou interesse em {pet.nome}.",
        )
    return JsonResponse({"id": adoption.pk, "status": adoption.status}, status=201)


def _adoption_data(request, adoption):
    return {
        "id": adoption.pk,
        "petId": adoption.pet_id,
        "petNome": adoption.pet.nome,
        "adotanteId": adoption.adotante_id,
        "adotanteNome": adoption.adotante.nome,
        "dataSolicitacao": adoption.data_adocao.isoformat(),
        "observacoes": adoption.observacoes,
        "status": adoption.status,
    }


@require_http_methods(["GET"])
def adoptions(request):
    if not request.user.is_authenticated:
        return _error("Entre na sua conta para consultar solicitações.", 401)
    if not request.user.is_staff and not _can_manage_pets(request.user):
        return _error(
            "Somente tutores, ONGs aprovadas e administradores podem consultar solicitações.",
            403,
        )

    records = Adocao.objects.select_related("pet", "adotante")
    if not request.user.is_staff:
        records = records.filter(pet__usuario=request.user)
    return JsonResponse({"adoptions": [_adoption_data(request, record) for record in records]})


@require_http_methods(["GET"])
def my_adoptions(request):
    if not request.user.is_authenticated:
        return _error("Entre na sua conta para acompanhar suas solicitações.", 401)

    records = (
        Adocao.objects.select_related("pet", "adotante")
        .filter(adotante=request.user)
    )
    return JsonResponse(
        {"adoptions": [_adoption_data(request, record) for record in records]}
    )


@require_http_methods(["POST"])
def cancel_adoption(request, adoption_id):
    if not request.user.is_authenticated:
        return _error("Entre na sua conta para cancelar uma solicitação.", 401)

    with transaction.atomic():
        adoption = get_object_or_404(
            Adocao.objects.select_for_update().select_related("pet", "pet__usuario"),
            pk=adoption_id,
        )
        if adoption.adotante_id != request.user.pk:
            return _error("Somente quem enviou a solicitação pode cancelá-la.", 403)
        if adoption.status != Adocao.Status.SOLICITADA:
            return _error("Só é possível cancelar solicitações ainda pendentes.", 409)

        adoption.status = Adocao.Status.CANCELADA
        adoption.save(update_fields=["status"])
        Notificacao.objects.create(
            usuario=adoption.pet.usuario,
            titulo="Solicitação de adoção cancelada",
            mensagem=(
                f"{request.user.nome} cancelou a solicitação para adotar "
                f"{adoption.pet.nome}."
            ),
        )

    return JsonResponse({"id": adoption.pk, "status": adoption.status})


def _report_data(request, report):
    image = report.pet.imagens.first() if report.pet_id else None
    return {
        "id": report.pk,
        "petId": report.pet_id,
        "petNome": report.anuncio_titulo,
        "petDescricao": report.pet.descricao if report.pet_id else "",
        "petFoto": (
            request.build_absolute_uri(image.url_imagem.url)
            if image and image.url_imagem
            else ""
        ),
        "anunciante": report.pet.usuario.nome if report.pet_id else "",
        "denunciante": report.denunciante.nome,
        "denuncianteEmail": report.denunciante.email,
        "motivo": report.get_motivo_display(),
        "detalhes": report.detalhes,
        "status": report.status,
        "notaRevisao": report.nota_revisao,
        "criadaEm": report.criada_em.isoformat(),
    }


@require_http_methods(["GET", "POST"])
def reports(request):
    if request.method == "GET":
        if not request.user.is_authenticated or not request.user.is_staff:
            return _error("Somente a equipe pode consultar denúncias.", 403)
        records = DenunciaAnuncio.objects.select_related(
            "pet__usuario",
            "denunciante",
            "revisado_por",
        )
        return JsonResponse(
            {"reports": [_report_data(request, item) for item in records]}
        )

    if not request.user.is_authenticated:
        return _error("Entre na sua conta para denunciar um anúncio.", 401)
    payload = _body(request)
    if payload is None:
        return _error("Envie os dados da denúncia em JSON.")
    pet = get_object_or_404(Pet, pk=payload.get("pet_id"))
    if pet.usuario_id == request.user.pk:
        return _error("Você não pode denunciar seu próprio anúncio.")

    reason = str(payload.get("motivo", ""))
    details = str(payload.get("detalhes", "")).strip()
    if reason not in DenunciaAnuncio.Motivo.values:
        return _error("Selecione um motivo válido para a denúncia.")
    if len(details) > 1000:
        return _error("Os detalhes da denúncia devem ter até 1.000 caracteres.")
    try:
        with transaction.atomic():
            report = DenunciaAnuncio.objects.create(
                pet=pet,
                anuncio_titulo=pet.nome,
                denunciante=request.user,
                motivo=reason,
                detalhes=details,
            )
    except IntegrityError:
        return _error("Você já denunciou este anúncio.", 409)
    return JsonResponse({"id": report.pk, "status": report.status}, status=201)


@require_http_methods(["PATCH"])
def review_report(request, report_id):
    if not request.user.is_authenticated or not request.user.is_staff:
        return _error("Somente a equipe pode revisar denúncias.", 403)
    payload = _body(request)
    if payload is None:
        return _error("Envie a decisão da denúncia em JSON.")
    status = str(payload.get("status", ""))
    note = str(payload.get("nota_revisao", "")).strip()
    if status not in {
        DenunciaAnuncio.Status.RESOLVIDA,
        DenunciaAnuncio.Status.DESCARTADA,
    }:
        return _error("Selecione uma decisão válida para a denúncia.")
    if len(note) > 1000:
        return _error("A nota de revisão deve ter até 1.000 caracteres.")

    with transaction.atomic():
        report = get_object_or_404(
            DenunciaAnuncio.objects.select_for_update(),
            pk=report_id,
        )
        if report.status != DenunciaAnuncio.Status.PENDENTE:
            return _error("Esta denúncia já foi revisada.", 409)
        report.status = status
        report.nota_revisao = note
        report.revisado_por = request.user
        report.revisada_em = timezone.now()
        report.save(
            update_fields=[
                "status",
                "nota_revisao",
                "revisado_por",
                "revisada_em",
            ]
        )
    report = DenunciaAnuncio.objects.select_related(
        "pet__usuario",
        "denunciante",
    ).get(pk=report.pk)
    return JsonResponse(_report_data(request, report))


@require_http_methods(["GET"])
def notifications(request):
    if not request.user.is_authenticated:
        return _error("Entre na sua conta para consultar notificações.", 401)

    records = Notificacao.objects.filter(usuario=request.user)
    unread_count = records.filter(lida=False).count()
    return JsonResponse(
        {
            "notifications": [
                {
                    "id": item.pk,
                    "titulo": item.titulo,
                    "mensagem": item.mensagem,
                    "lida": item.lida,
                    "data": item.data_notificacao.isoformat(),
                }
                for item in records[:50]
            ],
            "unreadCount": unread_count,
        }
    )


@require_http_methods(["POST"])
def mark_notification_read(request, notification_id):
    if not request.user.is_authenticated:
        return _error("Entre na sua conta para atualizar notificações.", 401)
    notification = get_object_or_404(
        Notificacao,
        pk=notification_id,
        usuario=request.user,
    )
    if not notification.lida:
        notification.lida = True
        notification.save(update_fields=["lida"])
    return JsonResponse(
        {
            "id": notification.pk,
            "lida": notification.lida,
            "unreadCount": Notificacao.objects.filter(
                usuario=request.user,
                lida=False,
            ).count(),
        }
    )


@require_http_methods(["POST"])
def update_adoption(request, adoption_id):
    if not request.user.is_authenticated:
        return _error("Entre na sua conta para decidir a solicitação.", 401)
    adoption = get_object_or_404(
        Adocao.objects.select_related("pet", "adotante"),
        pk=adoption_id,
    )
    if not request.user.is_staff and not _can_manage_pets(request.user):
        return _error("Somente tutores e ONGs aprovadas podem decidir solicitações.", 403)
    if adoption.pet.usuario_id != request.user.pk and not request.user.is_staff:
        return _error("Somente o tutor responsável pode decidir esta solicitação.", 403)

    payload = _body(request)
    if payload is None:
        return _error("Envie a decisão em JSON.")
    decision = str(payload.get("status", "")).strip().lower()
    allowed = {
        Adocao.Status.APROVADA,
        Adocao.Status.RECUSADA,
        Adocao.Status.CONCLUIDA,
    }
    if decision not in allowed:
        return _error("Decisão inválida.")

    pending_adoptions = []
    with transaction.atomic():
        adoption = Adocao.objects.select_for_update().select_related("pet").get(pk=adoption_id)
        if adoption.status == Adocao.Status.RECUSADA:
            return _error("Uma solicitação recusada não pode ser alterada.", 409)
        if decision == Adocao.Status.APROVADA:
            if adoption.status != Adocao.Status.SOLICITADA:
                return _error("A solicitação não está pendente.", 409)
            if Adocao.objects.filter(
                pet=adoption.pet,
                status=Adocao.Status.APROVADA,
            ).exclude(pk=adoption.pk).exists():
                return _error("Este pet já possui uma solicitação aprovada.", 409)
            adoption.status = Adocao.Status.APROVADA
            adoption.pet.status_adocao = Pet.StatusAdocao.EM_PROCESSO
        elif decision == Adocao.Status.RECUSADA:
            if adoption.status != Adocao.Status.SOLICITADA:
                return _error("A solicitação não está pendente.", 409)
            adoption.status = Adocao.Status.RECUSADA
        else:
            if adoption.status != Adocao.Status.APROVADA:
                return _error("A adoção precisa ser aprovada antes da conclusão.", 409)
            adoption.status = Adocao.Status.CONCLUIDA
            adoption.pet.status_adocao = Pet.StatusAdocao.ADOTADO
            pending_adoptions = list(
                Adocao.objects.filter(
                    pet=adoption.pet,
                    status=Adocao.Status.SOLICITADA,
                )
                .exclude(pk=adoption.pk)
                .select_related("adotante")
            )
            for other in pending_adoptions:
                other.status = Adocao.Status.RECUSADA
                other.save(update_fields=["status"])
        adoption.pet.save(update_fields=["status_adocao"])
        adoption.save(update_fields=["status"])
        notification_messages = {
            Adocao.Status.APROVADA: (
                "Solicitação de adoção aprovada",
                f"Sua solicitação para adotar {adoption.pet.nome} foi aprovada.",
            ),
            Adocao.Status.RECUSADA: (
                "Atualização da solicitação de adoção",
                f"Sua solicitação para adotar {adoption.pet.nome} não foi aprovada.",
            ),
            Adocao.Status.CONCLUIDA: (
                "Adoção concluída",
                f"A adoção de {adoption.pet.nome} foi concluída. Parabéns pela nova família!",
            ),
        }
        title, message = notification_messages[decision]
        Notificacao.objects.create(
            usuario=adoption.adotante,
            titulo=title,
            mensagem=message,
        )
        if decision == Adocao.Status.CONCLUIDA:
            for other in pending_adoptions:
                Notificacao.objects.create(
                    usuario=other.adotante,
                    titulo="Atualização da solicitação de adoção",
                    mensagem=f"A adoção de {adoption.pet.nome} foi concluída com outra família.",
                )

    return JsonResponse({"id": adoption.pk, "status": adoption.status})


def _message_data(message):
    return {
        "id": message.pk,
        "remetenteId": message.remetente_id,
        "remetente": message.remetente.nome,
        "destinatarioId": message.destinatario_id,
        "texto": message.mensagem,
        "data": message.data_envio.isoformat(),
        "lida": message.lida,
    }


@require_http_methods(["GET", "POST"])
def messages(request):
    if not request.user.is_authenticated:
        return _error("Entre na sua conta para acessar mensagens.", 401)
    if request.method == "GET":
        other_id = request.GET.get("with")
        if not other_id:
            return _error("Informe o usuário da conversa.")
        other = get_object_or_404(Usuario, pk=other_id)
        records = (
            Mensagem.objects.filter(
                Q(remetente=request.user, destinatario=other)
                | Q(remetente=other, destinatario=request.user)
            )
            .select_related("remetente", "destinatario")
            .order_by("data_envio", "id_mensagem")
        )
        records.filter(destinatario=request.user, lida=False).update(lida=True)
        unread_count = Mensagem.objects.filter(
            destinatario=request.user,
            lida=False,
        ).count()
        return JsonResponse(
            {
                "messages": [_message_data(item) for item in records],
                "unreadCount": unread_count,
            }
        )

    payload = _body(request)
    if payload is None:
        return _error("Envie os dados da mensagem em JSON.")
    text = str(payload.get("mensagem", "")).strip()
    if not text or len(text) > 5000:
        return _error("A mensagem deve ter entre 1 e 5.000 caracteres.")
    recipient = get_object_or_404(Usuario, pk=payload.get("destinatario_id"))
    if recipient.pk == request.user.pk:
        return _error("Não é possível enviar uma mensagem para si mesmo.")
    message = Mensagem.objects.create(
        remetente=request.user,
        destinatario=recipient,
        mensagem=text,
    )
    Notificacao.objects.create(
        usuario=recipient,
        titulo="Nova mensagem",
        mensagem=f"Você recebeu uma mensagem de {request.user.nome}.",
    )
    return JsonResponse({"message": _message_data(message)}, status=201)


@require_http_methods(["GET"])
def conversations(request):
    if not request.user.is_authenticated:
        return _error("Entre na sua conta para acessar mensagens.", 401)
    messages_for_user = Mensagem.objects.filter(
        Q(remetente=request.user) | Q(destinatario=request.user)
    ).select_related("remetente", "destinatario")
    contacts = {}
    unread_by_contact = {}
    unread_count = 0
    for message in messages_for_user:
        other = (
            message.destinatario
            if message.remetente_id == request.user.pk
            else message.remetente
        )
        contacts[other.pk] = other
        if message.destinatario_id == request.user.pk and not message.lida:
            unread_by_contact[other.pk] = unread_by_contact.get(other.pk, 0) + 1
            unread_count += 1
    result = []
    for other in contacts.values():
        records = (
            Mensagem.objects.filter(
                Q(remetente=request.user, destinatario=other)
                | Q(remetente=other, destinatario=request.user)
            )
            .select_related("remetente", "destinatario")
            .order_by("data_envio", "id_mensagem")
        )
        result.append(
            {
                "id": other.pk,
                "outroId": other.pk,
                "outroNome": other.nome,
                "mensagens": [_message_data(item) for item in records],
                "unreadCount": unread_by_contact.get(other.pk, 0),
            }
        )
    return JsonResponse({"conversations": result, "unreadCount": unread_count})


@require_http_methods(["PATCH"])
def update_profile(request):
    if not request.user.is_authenticated:
        return _error("Entre na sua conta para editar o perfil.", 401)
    payload = _body(request)
    if payload is None:
        return _error("Envie os dados do perfil em JSON.")
    nome = str(payload.get("nome", request.user.nome)).strip()
    bio = str(payload.get("bio", request.user.bio)).strip()
    tipo = str(payload.get("tipo", request.user.tipo_usuario))
    if not nome:
        return _error("O nome é obrigatório.")
    if tipo not in Usuario.TipoUsuario.values:
        return _error("Tipo de conta inválido.")
    if tipo == Usuario.TipoUsuario.ONG and request.user.tipo_usuario != Usuario.TipoUsuario.ONG:
        return _error(
            "Perfis de ONG precisam de aprovação administrativa.",
            403,
        )
    if tipo not in {
        Usuario.TipoUsuario.ADOTANTE,
        Usuario.TipoUsuario.TUTOR,
        Usuario.TipoUsuario.ONG,
    }:
        return _error("Tipo de conta inválido.")

    ong_status = request.user.ong_status
    ong_razao_social = request.user.ong_razao_social
    ong_cnpj = request.user.ong_cnpj
    ong_motivo_rejeicao = request.user.ong_motivo_rejeicao
    ong_revisado_em = request.user.ong_revisado_em
    ong_revisado_por = request.user.ong_revisado_por
    has_ong_details = "ong_razao_social" in payload or "ong_cnpj" in payload

    if tipo == Usuario.TipoUsuario.ONG and has_ong_details:
        razao_social = str(payload.get("ong_razao_social", "")).strip()
        cnpj = normalizar_cnpj(payload.get("ong_cnpj", ""))
        details_changed = (
            razao_social != request.user.ong_razao_social
            or cnpj != (request.user.ong_cnpj or "")
        )
        if request.user.ong_aprovada and details_changed:
            return _error(
                "Dados de uma ONG aprovada só podem ser alterados por um administrador.",
                403,
            )
        if not razao_social or not cnpj:
            return _error("Razão social e CNPJ são obrigatórios.")
        if not validar_cnpj(cnpj):
            return _error("Informe um CNPJ válido.")
        if Usuario.objects.filter(ong_cnpj=cnpj).exclude(pk=request.user.pk).exists():
            return _error("Este CNPJ já possui uma solicitação ou conta de ONG.", 409)
        ong_razao_social = razao_social
        ong_cnpj = cnpj
        if details_changed or ong_status in {
            Usuario.StatusONG.REJEITADA,
            Usuario.StatusONG.NAO_SOLICITADA,
        }:
            ong_status = Usuario.StatusONG.PENDENTE
            ong_motivo_rejeicao = ""
            ong_revisado_em = None
            ong_revisado_por = None
    elif (
        request.user.tipo_usuario == Usuario.TipoUsuario.ONG
        and tipo != Usuario.TipoUsuario.ONG
    ):
        ong_status = Usuario.StatusONG.NAO_SOLICITADA
        ong_motivo_rejeicao = ""
        ong_revisado_em = None
        ong_revisado_por = None

    request.user.nome = nome
    request.user.bio = bio
    request.user.tipo_usuario = tipo
    request.user.ong_status = ong_status
    request.user.ong_razao_social = ong_razao_social
    request.user.ong_cnpj = ong_cnpj
    request.user.ong_motivo_rejeicao = ong_motivo_rejeicao
    request.user.ong_revisado_em = ong_revisado_em
    request.user.ong_revisado_por = ong_revisado_por
    request.user.save(
        update_fields=[
            "nome",
            "bio",
            "tipo_usuario",
            "ong_status",
            "ong_razao_social",
            "ong_cnpj",
            "ong_motivo_rejeicao",
            "ong_revisado_em",
            "ong_revisado_por",
        ]
    )
    return JsonResponse({"user": _public_user(request, request.user)})


@require_http_methods(["POST"])
def update_profile_photo(request):
    if not request.user.is_authenticated:
        return _error("Entre na sua conta para atualizar a foto.", 401)
    upload = request.FILES.get("foto")
    if error := _image_error(upload):
        return _error(error)
    request.user.foto_perfil = upload
    request.user.save(update_fields=["foto_perfil"])
    return JsonResponse({"user": _public_user(request, request.user)})


@require_http_methods(["GET", "POST"])
def pet_stories(request):
    if request.method == "GET":
        cutoff = timezone.now() - timedelta(hours=24)
        records = (
            StoryMoment.objects.filter(data_criacao__gte=cutoff)
            .select_related("usuario")
            .order_by("-data_criacao")
        )
        return JsonResponse(
            {
                "stories": [
                    {
                        "id": item.pk,
                        "nome": item.nome_pet,
                        "usuario": item.usuario.nome,
                        "fotoPerfil": (
                            request.build_absolute_uri(item.usuario.foto_perfil.url)
                            if item.usuario.foto_perfil
                            else ""
                        ),
                        "imagem": request.build_absolute_uri(item.imagem.url),
                        "criadoEm": item.data_criacao.timestamp() * 1000,
                    }
                    for item in records
                ]
            }
        )
    if not request.user.is_authenticated:
        return _error("Entre na sua conta para publicar um story.", 401)
    if not _can_manage_pets(request.user):
        return _error("Somente tutores e ONGs aprovadas podem publicar stories.", 403)
    upload = request.FILES.get("imagem")
    if error := _image_error(upload):
        return _error(error)
    nome_pet = request.POST.get("nome_pet", "").strip()
    if not nome_pet:
        return _error("Informe o nome do pet.")
    story = StoryMoment.objects.create(
        usuario=request.user,
        nome_pet=nome_pet,
        imagem=upload,
    )
    return JsonResponse({"id": story.pk}, status=201)


def _video_data(request, video):
    return {
        "id": video.pk,
        "arquivo": request.build_absolute_uri(video.arquivo.url),
        "legenda": video.legenda,
        "usuarioId": video.usuario_id,
        "usuario": video.usuario.nome,
        "dataPublicacao": video.data_publicacao.isoformat(),
    }


@require_http_methods(["GET", "POST"])
def pet_videos(request):
    if request.method == "GET":
        records = VideoPet.objects.select_related("usuario")[:50]
        return JsonResponse(
            {"videos": [_video_data(request, video) for video in records]}
        )

    if not request.user.is_authenticated:
        return _error("Entre na sua conta para publicar um vídeo.", 401)
    if not _can_manage_pets(request.user):
        return _error(
            "Somente tutores e ONGs aprovadas podem publicar vídeos.",
            403,
        )

    upload = request.FILES.get("arquivo")
    if error := _video_error(upload):
        return _error(error)
    legenda = request.POST.get("legenda", "").strip()
    if len(legenda) > 200:
        return _error("A legenda deve ter no máximo 200 caracteres.")

    video = VideoPet.objects.create(
        usuario=request.user,
        arquivo=upload,
        legenda=legenda,
    )
    return JsonResponse({"video": _video_data(request, video)}, status=201)


@require_http_methods(["DELETE"])
def delete_pet_video(request, video_id):
    if not request.user.is_authenticated:
        return _error("Entre na sua conta para remover um vídeo.", 401)
    video = get_object_or_404(VideoPet, pk=video_id)
    if not request.user.is_staff and video.usuario_id != request.user.pk:
        return _error("Você não pode remover este vídeo.", 403)

    video_file = video.arquivo
    video.delete()
    video_file.delete(save=False)
    return JsonResponse({"ok": True})


def _history_data(request, history, viewer=None):
    likes = list(history.curtidas.values_list("usuario_id", flat=True))
    return {
        "id": history.pk,
        "nomePet": history.nome_pet,
        "tutorNome": history.usuario.nome,
        "tipo": history.tipo,
        "descricao": history.descricao,
        "fotoBefore": request.build_absolute_uri(history.foto_antes.url),
        "fotoAfter": request.build_absolute_uri(history.foto_depois.url),
        "data": history.data_publicacao.isoformat(),
        "reacoes": len(likes),
        "likedByMe": viewer is not None and viewer.pk in likes,
    }


@require_http_methods(["GET", "POST"])
def success_stories(request):
    if request.method == "GET":
        records = (
            HistoriaSucesso.objects.select_related("usuario")
            .prefetch_related("curtidas")
            .all()
        )
        viewer = request.user if request.user.is_authenticated else None
        return JsonResponse(
            {"stories": [_history_data(request, item, viewer) for item in records]}
        )
    if not request.user.is_authenticated:
        return _error("Entre na sua conta para publicar uma história.", 401)
    nome = request.POST.get("nome_pet", "").strip()
    tipo = request.POST.get("tipo", "").strip()
    descricao = request.POST.get("descricao", "").strip()
    before = request.FILES.get("foto_antes")
    after = request.FILES.get("foto_depois")
    if not nome or not tipo or not descricao:
        return _error("Nome do pet, tipo e história são obrigatórios.")
    if error := _image_error(before):
        return _error(f"Foto antes: {error}")
    if error := _image_error(after):
        return _error(f"Foto depois: {error}")
    history = HistoriaSucesso.objects.create(
        usuario=request.user,
        nome_pet=nome,
        tipo=tipo,
        descricao=descricao,
        foto_antes=before,
        foto_depois=after,
    )
    return JsonResponse(
        {"story": _history_data(request, history, request.user)},
        status=201,
    )


@require_http_methods(["POST"])
def toggle_history_like(request, history_id):
    if not request.user.is_authenticated:
        return _error("Entre na sua conta para reagir à história.", 401)
    history = get_object_or_404(HistoriaSucesso, pk=history_id)
    like, created = CurtidaHistoria.objects.get_or_create(
        historia=history,
        usuario=request.user,
    )
    if not created:
        like.delete()
    return JsonResponse(
        {
            "liked": created,
            "reacoes": history.curtidas.count(),
        }
    )
