from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils import timezone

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


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    ordering = ["email"]
    list_display = [
        "email",
        "nome",
        "tipo_usuario",
        "get_ong_status_display",
        "is_staff",
        "is_active",
    ]
    list_filter = ["tipo_usuario", "ong_status", "is_staff", "is_active"]
    search_fields = ["email", "nome", "ong_razao_social", "ong_cnpj"]
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (
            "Perfil",
            {
                "fields": (
                    "nome",
                    "tipo_usuario",
                    "telefone",
                    "bio",
                    "foto_perfil",
                )
            },
        ),
        (
            "Verificação de ONG",
            {
                "fields": (
                    "ong_razao_social",
                    "ong_cnpj",
                    "ong_status",
                    "ong_motivo_rejeicao",
                    "ong_revisado_em",
                    "ong_revisado_por",
                )
            },
        ),
        (
            "Permissões",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("Datas", {"fields": ("last_login", "data_cadastro")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "nome", "tipo_usuario", "password1", "password2"),
            },
        ),
    )
    readonly_fields = [
        "last_login",
        "data_cadastro",
        "ong_revisado_em",
        "ong_revisado_por",
    ]
    filter_horizontal = ["groups", "user_permissions"]

    def save_model(self, request, obj, form, change):
        previous_status = None
        if change:
            previous_status = (
                Usuario.objects.only("ong_status")
                .get(pk=obj.pk)
                .ong_status
            )

        if not change or previous_status != obj.ong_status:
            if obj.ong_status in {
                Usuario.StatusONG.APROVADA,
                Usuario.StatusONG.REJEITADA,
            }:
                obj.ong_revisado_em = timezone.now()
                obj.ong_revisado_por = request.user
            else:
                obj.ong_revisado_em = None
                obj.ong_revisado_por = None
        if obj.ong_status != Usuario.StatusONG.REJEITADA:
            obj.ong_motivo_rejeicao = ""

        super().save_model(request, obj, form, change)


admin.site.register(
    [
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
        VideoPet,
    ]
)
