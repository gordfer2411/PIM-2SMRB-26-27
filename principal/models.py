from django.conf import settings
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver


class EmailVerification(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='email_verification',
    )
    email_verified = models.BooleanField(default=False)


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_email_verification(sender, instance, created, **kwargs):
    if created:
        EmailVerification.objects.get_or_create(user=instance)


class Campo(models.Model):
    nombre = models.CharField(max_length=100)
    direccion = models.CharField(max_length=200)
    precio_hora = models.DecimalField(max_digits=8, decimal_places=2)

    class Meta:
        db_table = 'campos'
        managed = False

    def __str__(self):
        return self.nombre
class Reserva(models.Model):
    usuario_id = models.IntegerField()
    campo = models.ForeignKey(Campo, on_delete=models.DO_NOTHING, db_column='campo_id')
    fecha_inicio = models.DateTimeField()
    fecha_fin = models.DateTimeField()
    estado = models.CharField(max_length=30)

    class Meta:
        db_table = 'reservas'
        managed = False

    def __str__(self):
        return f"Reserva {self.id}"


class Partido(models.Model):
    reserva = models.OneToOneField(Reserva, on_delete=models.DO_NOTHING, db_column='reserva_id')
    creador_id = models.IntegerField()
    max_jugadores = models.IntegerField()
    descripcion = models.CharField(max_length=255)

    class Meta:
        db_table = 'partidos'
        managed = False

    def __str__(self):
        return f"Partido {self.id}"


class JugadorPartido(models.Model):
    partido = models.ForeignKey(Partido, on_delete=models.DO_NOTHING, db_column='partido_id')
    usuario_id = models.IntegerField()
    fecha_union = models.DateTimeField()

    class Meta:
        db_table = 'jugadores_partidos'
        managed = False

    def __str__(self):
        return f"Jugador {self.usuario_id}"