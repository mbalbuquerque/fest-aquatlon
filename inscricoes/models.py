from decimal import Decimal
import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


EVENT_DATE = timezone.datetime(
    2026, 12, 20
).date()

PROMO_END = timezone.datetime(
    2026, 9, 20
).date()

LOT_END = timezone.datetime(
    2026, 11, 16
).date()

MAX_SLOTS_GERAL = 210
MAX_SLOTS_PCD = 50


class Inscricao(models.Model):
    MINI = "MINI"
    SPRINT = "SPRINT"

    PP = "PP"
    P = "P"
    M = "M"
    G = "G"
    GG = "GG"
    XG = "XG"
    X2G = "2XG"
    X3G = "3XG"

    TAMANHOS_CAMISA = [
        (PP, "PP"),
        (P, "P"),
        (M, "M"),
        (G, "G"),
        (GG, "GG"),
        (XG, "XG"),
        (X2G, "2XG"),
        (X3G, "3XG"),
    ]

    MODALIDADES = [
        (
            MINI,
            "Mini Sprint — 500m natação + 2,5km corrida",
        ),
        (
            SPRINT,
            "Sprint — 1km natação + 5km corrida",
        ),
    ]

    tamanho_camisa = models.CharField(
        max_length=3,
        choices=TAMANHOS_CAMISA,
        verbose_name="Tamanho da camisa",
        blank=True,
        default="",
    )

    PENDENTE = "PENDENTE"
    PAGO = "PAGO"
    CANCELADO = "CANCELADO"

    STATUS = [
        (PENDENTE, "Aguardando pagamento"),
        (PAGO, "Pagamento confirmado"),
        (CANCELADO, "Cancelada"),
    ]

    numero = models.CharField(
        max_length=20,
        unique=True,
        blank=True,
    )
    
    token_publico = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )

    nome = models.CharField(
        max_length=150,
    )

    telefone = models.CharField(
        max_length=30,
    )

    email = models.EmailField()

    data_nascimento = models.DateField()

    modalidade = models.CharField(
        max_length=10,
        choices=MODALIDADES,
    )

    militar = models.BooleanField(
        default=False,
    )

    comprovante_militar = models.FileField(
        upload_to="comprovantes/militares/",
        blank=True,
        null=True,
    )

    # =====================================================
    # ATLETA PCD
    # =====================================================

    pcd = models.BooleanField(
        default=False,
        verbose_name="Atleta PCD",
    )

    comprovante_pcd = models.FileField(
        upload_to="comprovantes/pcd/",
        blank=True,
        null=True,
        verbose_name="Documento comprobatório PCD",
    )

    autorizacao_responsavel = models.FileField(
        upload_to="comprovantes/responsaveis/",
        blank=True,
        null=True,
    )

    lote = models.CharField(
        max_length=40,
        blank=True,
    )

    valor_inscricao = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=0,
    )

    valor_total = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=0,
    )

    status = models.CharField(
        max_length=12,
        choices=STATUS,
        default=PENDENTE,
    )

    criado_em = models.DateTimeField(
        auto_now_add=True,
    )

    atualizado_em = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = ["-criado_em"]
        verbose_name = "Inscrição"
        verbose_name_plural = "Inscrições"

    def __str__(self):
        return f"{self.numero or 'Nova'} — {self.nome}"

    @property
    def idade_no_evento(self):
        if not self.data_nascimento:
            return None

        nascimento = self.data_nascimento
        idade = EVENT_DATE.year - nascimento.year

        if (
            EVENT_DATE.month,
            EVENT_DATE.day,
        ) < (
            nascimento.month,
            nascimento.day,
        ):
            idade -= 1

        return idade

    def definir_valor(self):
        """
        Define lote, valor da inscrição e valor total
        conforme a data e o perfil do atleta.
        """

        hoje = timezone.localdate()
        taxa_servico = Decimal("7.00")
        idade = self.idade_no_evento

        # Inscrições encerradas após 07/11/2026
        if hoje > LOT_END:
            raise ValidationError("As inscrições estão encerradas.")

        # =====================================================
        # ATLETA PCD
        # =====================================================
        # Regulamento PCD:
        # lote único de 21/09/2026 a 05/11/2026
        # R$ 100,00 + R$ 7,00 de taxa
        if self.pcd:
            inicio_pcd = timezone.datetime(2026, 9, 21).date()
            fim_pcd = timezone.datetime(2026, 11, 5).date()

            if hoje < inicio_pcd:
                raise ValidationError(
                    "As inscrições PCD começam em 21/09/2026."
                )

            if hoje > fim_pcd:
                raise ValidationError(
                    "As inscrições PCD estão encerradas."
                )

            self.lote = "PCD — Lote Único"
            self.valor_inscricao = Decimal("100.00")
            self.valor_total = self.valor_inscricao + taxa_servico
            return

        # LOTE PROMOCIONAL
        # Até 20/09/2026
        if hoje <= PROMO_END:
            self.lote = "Promocional"
            self.valor_inscricao = Decimal("165.00")
            self.valor_total = self.valor_inscricao + taxa_servico
            return

        # 2º LOTE
        # 21/09/2026 até 07/11/2026
        self.lote = "2º Lote"

        if self.militar:
            self.valor_inscricao = Decimal("175.00")
        elif idade < 17 or idade >= 60:
            self.valor_inscricao = Decimal("165.00")
        else:
            self.valor_inscricao = Decimal("180.00")

        self.valor_total = self.valor_inscricao + taxa_servico

    def clean(self):
        idade = self.idade_no_evento

        if idade is None:
            return

        if idade < 12:
            raise ValidationError(
                "A idade mínima é 12 anos completos em 2026."
            )

        if idade < 18 and not self.autorizacao_responsavel:
            raise ValidationError(
                "Menores de 18 anos precisam da autorização "
                "do responsável."
            )

        if self.militar and not self.comprovante_militar:
            raise ValidationError(
                "Militares devem apresentar documento comprobatório."
            )

        if self.pcd and not self.comprovante_pcd:
            raise ValidationError(
                "Atletas PCD devem apresentar documento comprobatório."
            )

    def save(self, *args, **kwargs):
        # =====================================================
        # DEFINE VALORES DA INSCRIÇÃO
        # =====================================================
        self.definir_valor()

        # =====================================================
        # GERA NÚMERO ÚNICO DA INSCRIÇÃO
        # =====================================================
        if not self.numero:
            ultima_inscricao = (
                Inscricao.objects
                .exclude(numero="")
                .order_by("-id")
                .first()
            )

            if ultima_inscricao and ultima_inscricao.numero:
                try:
                    ultimo_numero = int(
                        ultima_inscricao.numero.split("-")[-1]
                    )
                except (ValueError, IndexError):
                    ultimo_numero = 0
            else:
                ultimo_numero = 0

            proximo_numero = ultimo_numero + 1
            self.numero = f"FA26-{proximo_numero:04d}"

        # =====================================================
        # SALVA UMA ÚNICA VEZ
        # =====================================================
        super().save(*args, **kwargs)


class Pagamento(models.Model):

    PENDENTE = "PENDENTE"
    PAGO = "PAGO"
    CANCELADO = "CANCELADO"
    EXPIRADO = "EXPIRADO"

    STATUS = [
        (PENDENTE, "Pendente"),
        (PAGO, "Pago"),
        (CANCELADO, "Cancelado"),
        (EXPIRADO, "Expirado"),
    ]

    MERCADO_PAGO = "MERCADO_PAGO"

    inscricao = models.OneToOneField(
        Inscricao,
        on_delete=models.CASCADE,
        related_name="pagamento",
    )

    plataforma = models.CharField(
        max_length=30,
        default=MERCADO_PAGO,
    )

    valor = models.DecimalField(
        max_digits=8,
        decimal_places=2,
    )

    link_pagamento = models.URLField(
        max_length=1000,
    )

    status = models.CharField(
        max_length=12,
        choices=STATUS,
        default=PENDENTE,
    )

    metodo = models.CharField(
        max_length=30,
        blank=True,
    )

    identificador_transacao = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
    )

    criado_em = models.DateTimeField(
        auto_now_add=True,
    )

    pago_em = models.DateTimeField(
        null=True,
        blank=True,
    )

    atualizado_em = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = "Pagamento"
        verbose_name_plural = "Pagamentos"
        ordering = ["-criado_em"]

    def __str__(self):
        return (
            f"{self.inscricao.numero} - "
            f"R$ {self.valor}"
        )
        
class Fornecedor(models.Model):
    nome = models.CharField(
        max_length=150
    )

    documento = models.CharField(
        max_length=30,
        blank=True
    )

    telefone = models.CharField(
        max_length=30,
        blank=True
    )

    email = models.EmailField(
        blank=True
    )

    endereco = models.CharField(
        max_length=255,
        blank=True
    )

    observacao = models.TextField(
        blank=True
    )

    ativo = models.BooleanField(
        default=True
    )

    criado_em = models.DateTimeField(
        auto_now_add=True
    )

    atualizado_em = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["nome"]
        verbose_name = "Fornecedor"
        verbose_name_plural = "Fornecedores"

    def __str__(self):
        return self.nome


class ContaPagar(models.Model):

    PENDENTE = "PENDENTE"
    PAGO = "PAGO"
    VENCIDO = "VENCIDO"
    CANCELADO = "CANCELADO"

    STATUS = [
        (PENDENTE, "Pendente"),
        (PAGO, "Pago"),
        (VENCIDO, "Vencida"),
        (CANCELADO, "Cancelada"),
    ]

    fornecedor = models.ForeignKey(
        Fornecedor,
        on_delete=models.PROTECT,
        related_name="contas_pagar"
    )

    descricao = models.CharField(
        max_length=200
    )

    categoria = models.CharField(
        max_length=100,
        default="Outros"
    )

    valor = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    vencimento = models.DateField()

    pago_em = models.DateField(
        null=True,
        blank=True
    )

    status = models.CharField(
        max_length=12,
        choices=STATUS,
        default=PENDENTE
    )

    forma_pagamento = models.CharField(
        max_length=50,
        blank=True
    )

    comprovante = models.FileField(
        upload_to="financeiro/contas_pagar/",
        blank=True,
        null=True
    )

    observacao = models.TextField(
        blank=True
    )

    criado_em = models.DateTimeField(
        auto_now_add=True
    )

    atualizado_em = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["vencimento"]
        verbose_name = "Conta a pagar"
        verbose_name_plural = "Contas a pagar"

    def __str__(self):
        return (
            f"{self.fornecedor.nome} - "
            f"R$ {self.valor}"
        )


class ContaReceber(models.Model):

    PENDENTE = "PENDENTE"
    RECEBIDO = "RECEBIDO"
    VENCIDO = "VENCIDO"
    CANCELADO = "CANCELADO"

    STATUS = [
        (PENDENTE, "Pendente"),
        (RECEBIDO, "Recebido"),
        (VENCIDO, "Vencido"),
        (CANCELADO, "Cancelado"),
    ]

    descricao = models.CharField(
        max_length=200
    )

    categoria = models.CharField(
        max_length=100,
        default="Outros"
    )

    valor = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    vencimento = models.DateField()

    recebido_em = models.DateField(
        null=True,
        blank=True
    )

    status = models.CharField(
        max_length=12,
        choices=STATUS,
        default=PENDENTE
    )

    inscricao = models.ForeignKey(
        "Inscricao",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="contas_receber"
    )

    observacao = models.TextField(
        blank=True
    )

    criado_em = models.DateTimeField(
        auto_now_add=True
    )

    atualizado_em = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["vencimento"]
        verbose_name = "Conta a receber"
        verbose_name_plural = "Contas a receber"

    def __str__(self):
        return (
            f"{self.descricao} - "
            f"R$ {self.valor}"
        )