from rest_framework import serializers


class DeporteResumenSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    nombre = serializers.CharField(read_only=True)


class DeporteSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    nombre = serializers.CharField(max_length=100)
    descripcion = serializers.CharField(required=False, allow_blank=True, allow_null=True, default=None)
    fecha_creacion = serializers.DateTimeField(read_only=True)


class ParticipanteSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    nombre = serializers.CharField(max_length=100)
    apellido = serializers.CharField(max_length=100)
    nombre_completo = serializers.CharField(read_only=True)
    email = serializers.EmailField()
    telefono = serializers.CharField(max_length=20, required=False, allow_blank=True, allow_null=True, default=None)
    fecha_creacion = serializers.DateTimeField(read_only=True)


class EventoResumenSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    nombre = serializers.CharField(read_only=True)
    deporte_id = serializers.IntegerField(read_only=True)
    deporte_nombre = serializers.CharField(source='deporte.nombre', read_only=True)
    fecha = serializers.DateTimeField(read_only=True)
    lugar = serializers.CharField(read_only=True)


class EventoSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    nombre = serializers.CharField(max_length=200)
    deporte_id = serializers.IntegerField()
    deporte_nombre = serializers.CharField(source='deporte.nombre', read_only=True)
    deporte = DeporteResumenSerializer(read_only=True)
    fecha = serializers.DateTimeField()
    lugar = serializers.CharField(max_length=200)
    descripcion = serializers.CharField(required=False, allow_blank=True, allow_null=True, default=None)
    total_participantes = serializers.SerializerMethodField()
    fecha_creacion = serializers.DateTimeField(read_only=True)

    def get_total_participantes(self, obj) -> int:
        return obj.participantes.count()


class InscripcionDetalleSerializer(serializers.Serializer):
    participante = ParticipanteSerializer(read_only=True)
    fecha_inscripcion = serializers.DateTimeField(read_only=True)
    numero_inscripcion = serializers.CharField(read_only=True, allow_null=True)


class InscripcionCreateSerializer(serializers.Serializer):
    participante_id = serializers.IntegerField()
    numero_inscripcion = serializers.CharField(
        max_length=50,
        required=False,
        allow_blank=True,
        allow_null=True,
        default=None,
    )


class EquipoSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    nombre = serializers.CharField(max_length=100)
    deporte_id = serializers.IntegerField()
    deporte_nombre = serializers.CharField(source='deporte.nombre', read_only=True)
    deporte = DeporteResumenSerializer(read_only=True)
    ciudad = serializers.CharField(max_length=100)
    fecha_fundacion = serializers.DateField(required=False, allow_null=True, default=None)
    fecha_creacion = serializers.DateTimeField(read_only=True)
