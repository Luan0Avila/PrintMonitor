from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class TemperatureHistory(models.Model):
    nozzle_actual = models.FloatField()
    nozzle_target = models.FloatField()

    bed_actual = models.FloatField()
    bed_target = models.FloatField()

    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-recorded_at",)
        verbose_name = "Histórico de temperatura"
        verbose_name_plural = "Históricos de temperatura"

    def __str__(self):
        return f"Temperatura registrada em {self.recorded_at}"


class PrinterStateHistory(models.Model):
    state = models.CharField(max_length=50)
    flags = models.JSONField(default=dict, blank=True)

    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-recorded_at",)
        verbose_name = "Histórico de estado"
        verbose_name_plural = "Históricos de estado"

    def __str__(self):
        return f"{self.state} - {self.recorded_at}"


class PrintJobHistory(models.Model):
    file_name = models.CharField(max_length=255)

    state = models.CharField(max_length=50)

    progress = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
        default=0,
    )

    print_time = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    print_time_left = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "Histórico de impressão"
        verbose_name_plural = "Históricos de impressão"

    def __str__(self):
        return f"{self.file_name} - {self.state}"


class Notification(models.Model):
    class EventType(models.TextChoices):
        PRINTER_DISCONNECTED = "printer_disconnected", "Impressora desconectada"
        PRINTER_RECONNECTED = "printer_reconnected", "Impressora reconectada"
        COMMUNICATION_ERROR = "communication_error", "Falha de comunicação"
        JOB_STARTED = "job_started", "Impressão iniciada"
        JOB_PAUSED = "job_paused", "Impressão pausada"
        JOB_RESUMED = "job_resumed", "Impressão retomada"
        JOB_COMPLETED = "job_completed", "Impressão concluída"
        JOB_CANCELLED = "job_cancelled", "Impressão cancelada"
        JOB_FAILED = "job_failed", "Falha na impressão"
        CAMERA_UNAVAILABLE = "camera_unavailable", "Câmera indisponível"
        CAMERA_RECOVERED = "camera_recovered", "Câmera recuperada"

    class Severity(models.TextChoices):
        INFO = "info", "Informação"
        WARNING = "warning", "Atenção"
        ERROR = "error", "Erro"
        CRITICAL = "critical", "Crítico"

    class EmailStatus(models.TextChoices):
        NOT_CONFIGURED = "not_configured", "Não configurado"
        PENDING = "pending", "Pendente"
        SENDING = "sending", "Enviando"
        SENT = "sent", "Enviado"
        FAILED = "failed", "Falhou"

    title = models.CharField(max_length=160)
    description = models.TextField()
    event_type = models.CharField(max_length=32, choices=EventType.choices)
    severity = models.CharField(max_length=12, choices=Severity.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    # Chave única apenas enquanto o problema estiver ativo; null após resolução.
    active_key = models.CharField(max_length=80, null=True, blank=True, unique=True)
    email_status = models.CharField(
        max_length=16,
        choices=EmailStatus.choices,
        default=EmailStatus.NOT_CONFIGURED,
    )
    email_attempted_at = models.DateTimeField(null=True, blank=True)
    email_error = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        verbose_name = "Notificação"
        verbose_name_plural = "Notificações"

    def __str__(self):
        return f"{self.title} - {self.created_at}"
