import json
from io import BytesIO, StringIO
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command, CommandError
from django.test import TestCase, override_settings
from PIL import Image

from .models import (
    Adocao,
    Curtida,
    ImagemPet,
    Mensagem,
    Pet,
    Publicacao,
    StoryMoment,
    Usuario,
    VideoPet,
)
from .validators import normalizar_cnpj, validar_cnpj


def jpeg_upload(name):
    image = Image.new("RGB", (2, 2), color="red")
    output = BytesIO()
    image.save(output, format="JPEG")
    return SimpleUploadedFile(name, output.getvalue(), content_type="image/jpeg")


class PetSocialApiTests(TestCase):
    def setUp(self):
        self.media_dir = TemporaryDirectory()
        self.addCleanup(self.media_dir.cleanup)
        self.settings_context = override_settings(MEDIA_ROOT=self.media_dir.name)
        self.settings_context.enable()
        self.addCleanup(self.settings_context.disable)
        self.user_model = get_user_model()

    def json_post(self, path, payload):
        return self.client.post(
            path,
            data=json.dumps(payload),
            content_type="application/json",
        )

    def test_cnpj_validation_accepts_numeric_and_alphanumeric_formats(self):
        self.assertEqual(normalizar_cnpj("11.222.333/0001-81"), "11222333000181")
        self.assertTrue(validar_cnpj("11.222.333/0001-81"))
        self.assertTrue(validar_cnpj("12ABC34501DE35"))
        self.assertFalse(validar_cnpj("11.222.333/0001-80"))
        self.assertFalse(validar_cnpj("00000000000000"))

    def test_admin_cannot_approve_without_cnpj_or_reject_without_reason(self):
        ong = self.user_model.objects.create_user(
            email="ong@example.com",
            nome="ONG Patas",
            password="StrongPass!834",
            tipo_usuario="ong",
            ong_status=Usuario.StatusONG.APROVADA,
        )

        with self.assertRaises(ValidationError):
            ong.full_clean()

        ong.ong_razao_social = "ONG Patas"
        ong.ong_cnpj = "11222333000181"
        ong.full_clean()
        ong.ong_status = Usuario.StatusONG.REJEITADA

        with self.assertRaises(ValidationError):
            ong.full_clean()

    def test_django_serves_integrated_pages_and_legacy_routes(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "/api/session/")
        self.assertContains(response, "/static/js/api.js")
        self.assertContains(self.client.get("/historias.html"), "/api/success-stories/")
        self.assertRedirects(
            self.client.get("/login.html?tipo=ong"),
            "/?login=1&tipo=ong",
            fetch_redirect_response=False,
        )

    def test_registration_hashes_password_and_starts_session(self):
        response = self.json_post(
            "/api/register/",
            {
                "nome": "Ana Silva",
                "email": "ana@example.com",
                "password": "StrongPass!834",
                "tipo": "adotante",
            },
        )

        self.assertEqual(response.status_code, 201)
        user = self.user_model.objects.get(email="ana@example.com")
        self.assertNotEqual(user.password, "StrongPass!834")
        self.assertTrue(user.check_password("StrongPass!834"))
        self.assertEqual(response.json()["user"]["id"], user.pk)
        self.assertEqual(self.client.get("/api/session/").json()["user"]["email"], user.email)

    def test_ong_registration_requires_admin_approval_before_publishing(self):
        response = self.json_post(
            "/api/register/",
            {
                "nome": "ONG Patas",
                "email": "ong@example.com",
                "password": "StrongPass!834",
                "tipo": "ong",
                "ong_razao_social": "ONG Patas",
                "ong_cnpj": "11.222.333/0001-81",
            },
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["user"]["ong_status"], "pendente")
        self.assertFalse(response.json()["user"]["ong_aprovada"])
        self.assertFalse(
            self.user_model.objects.get(email="ong@example.com").ong_aprovada
        )

        ong = self.user_model.objects.get(email="ong@example.com")
        self.assertEqual(ong.ong_cnpj, "11222333000181")
        duplicate_cnpj = self.json_post(
            "/api/register/",
            {
                "nome": "ONG Duplicada",
                "email": "outra-ong@example.com",
                "password": "StrongPass!834",
                "tipo": "ong",
                "ong_razao_social": "Outra ONG",
                "ong_cnpj": "11222333000181",
            },
        )
        self.assertEqual(duplicate_cnpj.status_code, 409)

        pet = Pet.objects.create(
            usuario=ong,
            nome="Mel",
            descricao="Carinhosa",
            especie="cao",
        )
        adopter = self.user_model.objects.create_user(
            email="adopter@example.com",
            nome="Adotante",
            password="StrongPass!834",
            tipo_usuario="adotante",
        )
        adoption = Adocao.objects.create(pet=pet, adotante=adopter)
        self.assertEqual(self.client.post("/api/pets/", {}).status_code, 403)
        self.assertEqual(self.client.post("/api/pet-stories/", {}).status_code, 403)
        self.assertEqual(self.client.get("/api/adoptions/").status_code, 403)
        self.assertEqual(
            self.client.post(
                f"/api/adoptions/{adoption.pk}/",
                {"status": "aprovada"},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                f"/api/pets/{pet.pk}/status/",
                {"status": "adotado"},
            ).status_code,
            403,
        )
        self.assertEqual(self.client.delete(f"/api/pets/{pet.pk}/").status_code, 403)

    def test_ong_registration_requires_valid_reason_and_cnpj(self):
        missing_fields = self.json_post(
            "/api/register/",
            {
                "nome": "ONG Patas",
                "email": "ong@example.com",
                "password": "StrongPass!834",
                "tipo": "ong",
            },
        )
        invalid_cnpj = self.json_post(
            "/api/register/",
            {
                "nome": "ONG Patas",
                "email": "ong@example.com",
                "password": "StrongPass!834",
                "tipo": "ong",
                "ong_razao_social": "ONG Patas",
                "ong_cnpj": "11.222.333/0001-80",
            },
        )

        self.assertEqual(missing_fields.status_code, 400)
        self.assertEqual(invalid_cnpj.status_code, 400)
        self.assertFalse(self.user_model.objects.exists())

    def test_approved_ong_can_publish_pets_and_stories(self):
        ong = self.user_model.objects.create_user(
            email="ong@example.com",
            nome="ONG Patas",
            password="StrongPass!834",
            tipo_usuario="ong",
            ong_razao_social="ONG Patas",
            ong_cnpj="11222333000181",
            ong_status=Usuario.StatusONG.APROVADA,
        )
        self.client.force_login(ong)
        pet_image = jpeg_upload("pet.jpg")
        pet_response = self.client.post(
            "/api/pets/",
            {
                "nome": "Mel",
                "descricao": "Carinhosa.",
                "especie": "cao",
                "foto": pet_image,
            },
        )
        story_image = jpeg_upload("story.jpg")
        story_response = self.client.post(
            "/api/pet-stories/",
            {"nome_pet": "Mel", "imagem": story_image},
        )

        self.assertEqual(pet_response.status_code, 201)
        self.assertEqual(story_response.status_code, 201)

    def test_image_upload_rejects_svg_including_mismatched_metadata(self):
        tutor = self.user_model.objects.create_user(
            email="tutor@example.com",
            nome="Tutor",
            password="StrongPass!834",
            tipo_usuario="tutor",
        )
        self.client.force_login(tutor)
        svg_content = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'

        declared_svg = self.client.post(
            "/api/pets/",
            {
                "nome": "Mel",
                "descricao": "Carinhosa.",
                "especie": "cao",
                "foto": SimpleUploadedFile(
                    "pet.svg",
                    svg_content,
                    content_type="image/svg+xml",
                ),
            },
        )
        disguised_svg = self.client.post(
            "/api/pets/",
            {
                "nome": "Mel",
                "descricao": "Carinhosa.",
                "especie": "cao",
                "foto": SimpleUploadedFile(
                    "pet.jpg",
                    svg_content,
                    content_type="image/jpeg",
                ),
            },
        )

        self.assertEqual(declared_svg.status_code, 400)
        self.assertEqual(disguised_svg.status_code, 400)
        self.assertFalse(Pet.objects.exists())

    def test_approved_ong_can_publish_and_delete_its_video(self):
        ong = self.user_model.objects.create_user(
            email="ong@example.com",
            nome="ONG Patas",
            password="StrongPass!834",
            tipo_usuario="ong",
            ong_razao_social="ONG Patas",
            ong_cnpj="11222333000181",
            ong_status=Usuario.StatusONG.APROVADA,
        )
        self.client.force_login(ong)
        video_file = SimpleUploadedFile(
            "mel.mp4",
            b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00",
            content_type="video/mp4",
        )

        response = self.client.post(
            "/api/videos/",
            {"legenda": "A Mel brincando!", "arquivo": video_file},
        )

        self.assertEqual(response.status_code, 201)
        video_id = response.json()["video"]["id"]
        video = VideoPet.objects.get(pk=video_id)
        self.assertEqual(video.legenda, "A Mel brincando!")
        self.assertTrue(video.arquivo.storage.exists(video.arquivo.name))
        feed = self.client.get("/api/videos/").json()["videos"]
        self.assertEqual(feed[0]["usuario"], "ONG Patas")
        self.assertEqual(feed[0]["legenda"], "A Mel brincando!")

        other_user = self.user_model.objects.create_user(
            email="other@example.com",
            nome="Outra pessoa",
            password="StrongPass!834",
        )
        self.client.force_login(other_user)
        self.assertEqual(
            self.client.delete(f"/api/videos/{video_id}/").status_code,
            403,
        )

        self.client.force_login(ong)
        self.assertEqual(
            self.client.delete(f"/api/videos/{video_id}/").status_code,
            200,
        )
        self.assertFalse(VideoPet.objects.filter(pk=video_id).exists())
        self.assertFalse(video.arquivo.storage.exists(video.arquivo.name))

    def test_video_upload_checks_permissions_format_and_file_signature(self):
        pending_ong = self.user_model.objects.create_user(
            email="pending@example.com",
            nome="ONG Pendente",
            password="StrongPass!834",
            tipo_usuario="ong",
            ong_razao_social="ONG Pendente",
            ong_cnpj="12ABC34501DE35",
            ong_status=Usuario.StatusONG.PENDENTE,
        )
        valid_content = b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00"
        unauthenticated = self.client.post(
            "/api/videos/",
            {
                "arquivo": SimpleUploadedFile(
                    "mel.mp4",
                    valid_content,
                    content_type="video/mp4",
                )
            },
        )
        self.client.force_login(pending_ong)
        blocked = self.client.post(
            "/api/videos/",
            {
                "arquivo": SimpleUploadedFile(
                    "mel.mp4",
                    valid_content,
                    content_type="video/mp4",
                )
            },
        )
        self.assertEqual(unauthenticated.status_code, 401)
        self.assertEqual(blocked.status_code, 403)

        approved_ong = self.user_model.objects.create_user(
            email="approved@example.com",
            nome="ONG Aprovada",
            password="StrongPass!834",
            tipo_usuario="ong",
            ong_razao_social="ONG Aprovada",
            ong_cnpj="11222333000181",
            ong_status=Usuario.StatusONG.APROVADA,
        )
        self.client.force_login(approved_ong)
        unsupported = self.client.post(
            "/api/videos/",
            {
                "arquivo": SimpleUploadedFile(
                    "filme.mov",
                    valid_content,
                    content_type="video/quicktime",
                )
            },
        )
        invalid_signature = self.client.post(
            "/api/videos/",
            {
                "arquivo": SimpleUploadedFile(
                    "invalido.mp4",
                    b"not a real mp4 file",
                    content_type="video/mp4",
                )
            },
        )
        too_large = self.client.post(
            "/api/videos/",
            {
                "arquivo": SimpleUploadedFile(
                    "grande.mp4",
                    b"\x00" * (20 * 1024 * 1024 + 1),
                    content_type="video/mp4",
                )
            },
        )
        webm = self.client.post(
            "/api/videos/",
            {
                "arquivo": SimpleUploadedFile(
                    "nino.webm",
                    b"\x1a\x45\xdf\xa3\x93\x42\x82\x88webm",
                    content_type="video/webm",
                )
            },
        )
        self.assertEqual(unsupported.status_code, 400)
        self.assertEqual(invalid_signature.status_code, 400)
        self.assertEqual(too_large.status_code, 400)
        self.assertEqual(webm.status_code, 201)
        self.assertEqual(VideoPet.objects.count(), 1)

    def test_rejected_ong_can_resubmit_and_approved_details_are_immutable(self):
        ong = self.user_model.objects.create_user(
            email="ong@example.com",
            nome="ONG Patas",
            password="StrongPass!834",
            tipo_usuario="ong",
            ong_razao_social="ONG Patas",
            ong_cnpj="11222333000181",
            ong_status=Usuario.StatusONG.REJEITADA,
            ong_motivo_rejeicao="Envie dados legíveis.",
        )
        self.client.force_login(ong)

        resubmission = self.client.patch(
            "/api/profile/",
            data=json.dumps(
                {
                    "nome": "ONG Patas",
                    "bio": "",
                    "tipo": "ong",
                    "ong_razao_social": "ONG Patas",
                    "ong_cnpj": "11222333000181",
                }
            ),
            content_type="application/json",
        )

        self.assertEqual(resubmission.status_code, 200)
        self.assertEqual(resubmission.json()["user"]["ong_status"], "pendente")
        self.assertEqual(resubmission.json()["user"]["ong_motivo_rejeicao"], "")

        ong.ong_status = Usuario.StatusONG.APROVADA
        ong.ong_motivo_rejeicao = ""
        ong.save(update_fields=["ong_status", "ong_motivo_rejeicao"])
        unchanged_details = self.client.patch(
            "/api/profile/",
            data=json.dumps(
                {
                    "nome": "ONG Patas",
                    "bio": "",
                    "tipo": "ong",
                    "ong_razao_social": "ONG Patas",
                    "ong_cnpj": "11222333000181",
                }
            ),
            content_type="application/json",
        )
        changed_details = self.client.patch(
            "/api/profile/",
            data=json.dumps(
                {
                    "nome": "ONG Patas",
                    "bio": "",
                    "tipo": "ong",
                    "ong_razao_social": "ONG Patas Alterada",
                    "ong_cnpj": "11222333000181",
                }
            ),
            content_type="application/json",
        )

        self.assertEqual(unchanged_details.status_code, 200)
        self.assertEqual(
            unchanged_details.json()["user"]["ong_status"],
            "aprovada",
        )
        self.assertEqual(changed_details.status_code, 403)

    def test_invalid_login_does_not_create_session(self):
        self.user_model.objects.create_user(
            email="tutor@example.com",
            nome="Tutor",
            password="StrongPass!834",
            tipo_usuario="tutor",
        )

        response = self.json_post(
            "/api/login/",
            {"email": "tutor@example.com", "password": "incorrect-password"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertIsNone(self.client.get("/api/session/").json()["user"])

        valid_response = self.json_post(
            "/api/login/",
            {"email": "tutor@example.com", "password": "StrongPass!834"},
        )

        self.assertEqual(valid_response.status_code, 200)
        self.assertEqual(valid_response.json()["user"]["email"], "tutor@example.com")

    def test_pet_like_and_adoption_are_saved_in_database(self):
        tutor = self.user_model.objects.create_user(
            email="tutor@example.com",
            nome="Tutor",
            password="StrongPass!834",
            tipo_usuario="tutor",
        )
        adopter = self.user_model.objects.create_user(
            email="adopter@example.com",
            nome="Adotante",
            password="StrongPass!834",
            tipo_usuario="adotante",
        )
        self.client.force_login(tutor)
        upload = jpeg_upload("pet.jpg")
        response = self.client.post(
            "/api/pets/",
            {
                "nome": "Mel",
                "descricao": "Carinhosa e brincalhona.",
                "especie": "cao",
                "idade": "Filhote",
                "porte": "Pequeno",
                "foto": upload,
            },
        )

        self.assertEqual(response.status_code, 201)
        pet = Pet.objects.get(nome="Mel")
        publication = Publicacao.objects.get(pet=pet)
        self.assertEqual(ImagemPet.objects.filter(pet=pet).count(), 1)

        self.client.force_login(adopter)
        like_response = self.client.post(f"/api/pets/{pet.pk}/likes/")
        adoption_response = self.client.post(f"/api/pets/{pet.pk}/adoptions/")

        self.assertEqual(like_response.status_code, 200)
        self.assertTrue(like_response.json()["liked"])
        self.assertEqual(Curtida.objects.filter(publicacao=publication).count(), 1)
        self.assertEqual(adoption_response.status_code, 201)
        self.assertEqual(Adocao.objects.get(pet=pet).adotante, adopter)
        self.assertEqual(Mensagem.objects.filter(remetente=adopter, destinatario=tutor).count(), 1)

    def test_adoption_approval_and_completion_update_pet_status(self):
        tutor = self.user_model.objects.create_user(
            email="tutor@example.com",
            nome="Tutor",
            password="StrongPass!834",
            tipo_usuario="tutor",
        )
        adopter = self.user_model.objects.create_user(
            email="adopter@example.com",
            nome="Adotante",
            password="StrongPass!834",
            tipo_usuario="adotante",
        )
        pet = Pet.objects.create(
            usuario=tutor,
            nome="Mel",
            descricao="Carinhosa",
            especie="cao",
        )
        adoption = Adocao.objects.create(pet=pet, adotante=adopter)

        self.client.force_login(tutor)
        approval = self.json_post(
            f"/api/adoptions/{adoption.pk}/",
            {"status": "aprovada"},
        )
        self.assertEqual(approval.status_code, 200)
        adoption.refresh_from_db()
        pet.refresh_from_db()
        self.assertEqual(adoption.status, "aprovada")
        self.assertEqual(pet.status_adocao, "em-processo")

        completion = self.json_post(
            f"/api/adoptions/{adoption.pk}/",
            {"status": "concluida"},
        )
        self.assertEqual(completion.status_code, 200)
        adoption.refresh_from_db()
        pet.refresh_from_db()
        self.assertEqual(adoption.status, "concluida")
        self.assertEqual(pet.status_adocao, "adotado")

    def test_adoption_decision_requires_the_responsible_tutor(self):
        tutor = self.user_model.objects.create_user(
            email="tutor@example.com",
            nome="Tutor",
            password="StrongPass!834",
            tipo_usuario="tutor",
        )
        other_tutor = self.user_model.objects.create_user(
            email="other@example.com",
            nome="Outro Tutor",
            password="StrongPass!834",
            tipo_usuario="tutor",
        )
        adopter = self.user_model.objects.create_user(
            email="adopter@example.com",
            nome="Adotante",
            password="StrongPass!834",
            tipo_usuario="adotante",
        )
        pet = Pet.objects.create(
            usuario=tutor,
            nome="Mel",
            descricao="Carinhosa",
            especie="cao",
        )
        adoption = Adocao.objects.create(pet=pet, adotante=adopter)

        self.client.force_login(other_tutor)
        response = self.json_post(
            f"/api/adoptions/{adoption.pk}/",
            {"status": "aprovada"},
        )
        self.assertEqual(response.status_code, 403)

    def test_refused_adoption_cannot_be_changed_again(self):
        tutor = self.user_model.objects.create_user(
            email="tutor@example.com",
            nome="Tutor",
            password="StrongPass!834",
            tipo_usuario="tutor",
        )
        adopter = self.user_model.objects.create_user(
            email="adopter@example.com",
            nome="Adotante",
            password="StrongPass!834",
            tipo_usuario="adotante",
        )
        pet = Pet.objects.create(
            usuario=tutor,
            nome="Mel",
            descricao="Carinhosa",
            especie="cao",
        )
        adoption = Adocao.objects.create(pet=pet, adotante=adopter)

        self.client.force_login(tutor)
        refused = self.json_post(
            f"/api/adoptions/{adoption.pk}/",
            {"status": "recusada"},
        )
        self.assertEqual(refused.status_code, 200)

        changed = self.json_post(
            f"/api/adoptions/{adoption.pk}/",
            {"status": "aprovada"},
        )
        self.assertEqual(changed.status_code, 409)

    def test_cannot_complete_adoption_before_approval(self):
        tutor = self.user_model.objects.create_user(
            email="tutor@example.com",
            nome="Tutor",
            password="StrongPass!834",
            tipo_usuario="tutor",
        )
        adopter = self.user_model.objects.create_user(
            email="adopter@example.com",
            nome="Adotante",
            password="StrongPass!834",
            tipo_usuario="adotante",
        )
        pet = Pet.objects.create(
            usuario=tutor,
            nome="Mel",
            descricao="Carinhosa",
            especie="cao",
        )
        adoption = Adocao.objects.create(pet=pet, adotante=adopter)

        self.client.force_login(tutor)
        response = self.json_post(
            f"/api/adoptions/{adoption.pk}/",
            {"status": "concluida"},
        )
        self.assertEqual(response.status_code, 409)

    def test_profile_cannot_self_promote_to_ong(self):
        adopter = self.user_model.objects.create_user(
            email="adopter@example.com",
            nome="Adotante",
            password="StrongPass!834",
            tipo_usuario="adotante",
        )
        self.client.force_login(adopter)

        response = self.client.patch(
            "/api/profile/",
            data=json.dumps(
                {"nome": "Adotante", "bio": "Perfil", "tipo": "ong"}
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_pet_creation_requires_a_tutor_account(self):
        adopter = self.user_model.objects.create_user(
            email="adopter@example.com",
            nome="Adotante",
            password="StrongPass!834",
            tipo_usuario="adotante",
        )
        self.client.force_login(adopter)

        response = self.client.post("/api/pets/", {})

        self.assertEqual(response.status_code, 403)

    def test_only_tutors_and_organizations_can_publish_pet_stories(self):
        adopter = self.user_model.objects.create_user(
            email="adopter@example.com",
            nome="Adotante",
            password="StrongPass!834",
            tipo_usuario="adotante",
        )
        self.client.force_login(adopter)
        story_image = SimpleUploadedFile(
            "story.jpg",
            b"test-image",
            content_type="image/jpeg",
        )

        response = self.client.post(
            "/api/pet-stories/",
            {"nome_pet": "Mel", "imagem": story_image},
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(StoryMoment.objects.count(), 0)


class SeedDemoCommandTests(TestCase):
    def setUp(self):
        self.media_dir = TemporaryDirectory()
        self.addCleanup(self.media_dir.cleanup)

    @override_settings(DEBUG=True)
    def test_seed_creates_demo_accounts_pets_and_pending_adoption(self):
        with override_settings(MEDIA_ROOT=self.media_dir.name):
            with patch(
                "api.management.commands.seed_demo.getpass",
                side_effect=["Verde!Bambu842#", "Verde!Bambu842#"],
            ):
                call_command("seed_demo", confirm=True, stdout=StringIO())

            users = Usuario.objects.order_by("email")
            self.assertEqual(users.count(), 3)
            adopter = Usuario.objects.get(
                email="demo.adotante@petsocial.test"
            )
            approved_ong = Usuario.objects.get(
                email="demo.ong.aprovada@petsocial.test"
            )
            pending_ong = Usuario.objects.get(
                email="demo.ong.pendente@petsocial.test"
            )
            self.assertTrue(adopter.check_password("Verde!Bambu842#"))
            self.assertTrue(approved_ong.ong_aprovada)
            self.assertEqual(
                pending_ong.ong_status,
                Usuario.StatusONG.PENDENTE,
            )
            self.assertEqual(Pet.objects.filter(usuario=approved_ong).count(), 2)
            self.assertEqual(ImagemPet.objects.count(), 2)
            self.assertEqual(Publicacao.objects.count(), 2)
            self.assertEqual(Adocao.objects.count(), 1)
            self.assertEqual(
                Adocao.objects.get().status,
                Adocao.Status.SOLICITADA,
            )
            demo_video = VideoPet.objects.get(usuario=approved_ong)
            self.assertEqual(
                demo_video.legenda,
                "Conheça a Mel: uma nova chance começa com um encontro!",
            )
            self.assertTrue(demo_video.arquivo.storage.exists(
                demo_video.arquivo.name
            ))
            with demo_video.arquivo.open("rb") as demo_clip:
                self.assertEqual(demo_clip.read(4), b"\x1a\x45\xdf\xa3")

    @override_settings(DEBUG=True)
    def test_seed_repeat_does_not_duplicate_or_reset_demo_state(self):
        with override_settings(MEDIA_ROOT=self.media_dir.name):
            with patch(
                "api.management.commands.seed_demo.getpass",
                side_effect=["Verde!Bambu842#", "Verde!Bambu842#"],
            ):
                call_command("seed_demo", confirm=True, stdout=StringIO())

            adoption = Adocao.objects.get()
            adoption.status = Adocao.Status.APROVADA
            adoption.save(update_fields=["status"])
            pending_ong = Usuario.objects.get(
                email="demo.ong.pendente@petsocial.test"
            )
            pending_ong.ong_status = Usuario.StatusONG.APROVADA
            pending_ong.save(update_fields=["ong_status"])

            with patch(
                "api.management.commands.seed_demo.getpass"
            ) as password_prompt:
                call_command("seed_demo", confirm=True, stdout=StringIO())

            self.assertEqual(Usuario.objects.count(), 3)
            self.assertEqual(Pet.objects.count(), 2)
            self.assertEqual(Adocao.objects.count(), 1)
            self.assertEqual(VideoPet.objects.count(), 1)
            self.assertEqual(
                Adocao.objects.get().status,
                Adocao.Status.APROVADA,
            )
            self.assertEqual(
                Usuario.objects.get(
                    email="demo.ong.pendente@petsocial.test"
                ).ong_status,
                Usuario.StatusONG.APROVADA,
            )
            password_prompt.assert_not_called()

    @override_settings(DEBUG=False)
    def test_seed_refuses_to_run_without_debug(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo", confirm=True, stdout=StringIO())
        self.assertEqual(Usuario.objects.count(), 0)

    @override_settings(DEBUG=True)
    def test_seed_requires_explicit_confirmation(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo", stdout=StringIO())
        self.assertEqual(Usuario.objects.count(), 0)
