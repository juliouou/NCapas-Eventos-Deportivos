from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView
from .forms import DeporteForm, EquipoForm, EventoForm, ParticipanteForm
from .services import (
    DeporteService,
    EquipoService,
    EventoService,
    ParticipanteService,
    SistemaService,
)


def _obtener_o_404(servicio_fn, obj_id: int, mensaje: str):
    obj = servicio_fn(obj_id)
    if not obj:
        raise Http404(mensaje)
    return obj


# ==================== VISTAS PARA DEPORTES ====================

class DeporteListView(ListView):
    """Vista para listar todos los deportes"""
    template_name = 'eventos/lista_deportes.html'
    context_object_name = 'deportes'

    def get_queryset(self):
        return DeporteService.obtener_todos()


class DeporteCreateView(CreateView):
    """Vista para crear un nuevo deporte"""
    form_class = DeporteForm
    template_name = 'eventos/crear_deporte.html'
    success_url = reverse_lazy('eventos:lista_deportes')

    def form_valid(self, form):
        try:
            nombre = form.cleaned_data['nombre']
            descripcion = form.cleaned_data.get('descripcion', '')
            DeporteService.crear(nombre=nombre, descripcion=descripcion)
            messages.success(self.request, f'Deporte "{nombre}" creado exitosamente.')
            return redirect(self.success_url)
        except ValidationError as e:
            messages.error(self.request, str(e))
            return self.form_invalid(form)


class DeporteDetailView(DetailView):
    """Vista para ver los detalles de un deporte"""
    template_name = 'eventos/detalle_deporte.html'
    context_object_name = 'deporte'

    def get_object(self, queryset=None):
        return _obtener_o_404(DeporteService.obtener_por_id, self.kwargs.get('pk'), 'Deporte no encontrado.')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['eventos'] = EventoService.obtener_por_deporte(self.object.id)
        return context


class DeporteUpdateView(UpdateView):
    """Vista para actualizar un deporte"""
    form_class = DeporteForm
    template_name = 'eventos/crear_deporte.html'
    success_url = reverse_lazy('eventos:lista_deportes')

    def get_object(self, queryset=None):
        return _obtener_o_404(DeporteService.obtener_por_id, self.kwargs.get('pk'), 'Deporte no encontrado.')

    def form_valid(self, form):
        try:
            deporte_id = self.kwargs.get('pk')
            nombre = form.cleaned_data.get('nombre')
            descripcion = form.cleaned_data.get('descripcion')
            DeporteService.actualizar(deporte_id, nombre=nombre, descripcion=descripcion)
            messages.success(self.request, 'Deporte actualizado exitosamente.')
            return redirect(self.success_url)
        except ValidationError as e:
            messages.error(self.request, str(e))
            return self.form_invalid(form)


class DeporteDeleteView(DeleteView):
    """Vista para eliminar un deporte"""
    template_name = 'eventos/eliminar_deporte.html'
    success_url = reverse_lazy('eventos:lista_deportes')

    def get_object(self, queryset=None):
        return _obtener_o_404(DeporteService.obtener_por_id, self.kwargs.get('pk'), 'Deporte no encontrado.')

    def form_valid(self, form):
        try:
            deporte_id = self.kwargs.get('pk')
            DeporteService.eliminar(deporte_id)
            messages.success(self.request, 'Deporte eliminado exitosamente.')
            return redirect(self.success_url)
        except ValidationError as e:
            messages.error(self.request, str(e))
            return redirect(self.success_url)


# ==================== VISTAS PARA PARTICIPANTES ====================

class ParticipanteListView(ListView):
    """Vista para listar todos los participantes"""
    template_name = 'eventos/lista_participantes.html'
    context_object_name = 'participantes'

    def get_queryset(self):
        return ParticipanteService.obtener_todos()


class ParticipanteCreateView(CreateView):
    """Vista para crear un nuevo participante"""
    form_class = ParticipanteForm
    template_name = 'eventos/crear_participante.html'
    success_url = reverse_lazy('eventos:lista_participantes')

    def form_valid(self, form):
        try:
            nombre = form.cleaned_data['nombre']
            apellido = form.cleaned_data['apellido']
            email = form.cleaned_data['email']
            telefono = form.cleaned_data.get('telefono', '')
            ParticipanteService.crear(
                nombre=nombre,
                apellido=apellido,
                email=email,
                telefono=telefono
            )
            messages.success(self.request, f'Participante "{nombre} {apellido}" creado exitosamente.')
            return redirect(self.success_url)
        except ValidationError as e:
            messages.error(self.request, str(e))
            return self.form_invalid(form)


class ParticipanteDetailView(DetailView):
    """Vista para ver los detalles de un participante"""
    template_name = 'eventos/detalle_participante.html'
    context_object_name = 'participante'

    def get_object(self, queryset=None):
        return _obtener_o_404(
            ParticipanteService.obtener_por_id,
            self.kwargs.get('pk'),
            'Participante no encontrado.'
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['eventos'] = ParticipanteService.obtener_eventos_inscritos(self.object.id)
        return context


class ParticipanteUpdateView(UpdateView):
    """Vista para actualizar un participante"""
    form_class = ParticipanteForm
    template_name = 'eventos/crear_participante.html'
    success_url = reverse_lazy('eventos:lista_participantes')

    def get_object(self, queryset=None):
        return _obtener_o_404(
            ParticipanteService.obtener_por_id,
            self.kwargs.get('pk'),
            'Participante no encontrado.'
        )

    def form_valid(self, form):
        try:
            participante_id = self.kwargs.get('pk')
            nombre = form.cleaned_data.get('nombre')
            apellido = form.cleaned_data.get('apellido')
            email = form.cleaned_data.get('email')
            telefono = form.cleaned_data.get('telefono')
            ParticipanteService.actualizar(
                participante_id,
                nombre=nombre,
                apellido=apellido,
                email=email,
                telefono=telefono
            )
            messages.success(self.request, 'Participante actualizado exitosamente.')
            return redirect(self.success_url)
        except ValidationError as e:
            messages.error(self.request, str(e))
            return self.form_invalid(form)


class ParticipanteDeleteView(DeleteView):
    """Vista para eliminar un participante"""
    template_name = 'eventos/eliminar_participante.html'
    success_url = reverse_lazy('eventos:lista_participantes')

    def get_object(self, queryset=None):
        return _obtener_o_404(
            ParticipanteService.obtener_por_id,
            self.kwargs.get('pk'),
            'Participante no encontrado.'
        )

    def form_valid(self, form):
        try:
            participante_id = self.kwargs.get('pk')
            ParticipanteService.eliminar(participante_id)
            messages.success(self.request, 'Participante eliminado exitosamente.')
            return redirect(self.success_url)
        except ValidationError as e:
            messages.error(self.request, str(e))
            return redirect(self.success_url)


# ==================== VISTAS PARA EVENTOS ====================

class EventoListView(ListView):
    """Vista para listar eventos con filtros por temporalidad y deporte"""
    template_name = 'eventos/lista_eventos.html'
    context_object_name = 'eventos'

    def get_queryset(self):
        filtro = self.request.GET.get('filtro', 'todos')
        deporte_raw = self.request.GET.get('deporte_id', '').strip()
        deporte_id = int(deporte_raw) if deporte_raw.isdigit() else None
        try:
            return EventoService.filtrar(filtro=filtro, deporte_id=deporte_id)
        except ValidationError as e:
            messages.error(self.request, str(e))
            return EventoService.obtener_todos()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['filtro_actual'] = self.request.GET.get('filtro', 'todos')
        context['deporte_actual'] = self.request.GET.get('deporte_id', '')
        context['deportes'] = DeporteService.obtener_todos()
        return context


class EventoCreateView(CreateView):
    """Vista para crear un nuevo evento"""
    form_class = EventoForm
    template_name = 'eventos/crear_evento.html'
    success_url = reverse_lazy('eventos:lista_eventos')

    def form_valid(self, form):
        try:
            nombre = form.cleaned_data['nombre']
            deporte_id = form.cleaned_data['deporte'].id
            fecha = form.cleaned_data['fecha']
            lugar = form.cleaned_data['lugar']
            descripcion = form.cleaned_data.get('descripcion', '')
            EventoService.crear(
                nombre=nombre,
                deporte_id=deporte_id,
                fecha=fecha,
                lugar=lugar,
                descripcion=descripcion
            )
            messages.success(self.request, f'Evento "{nombre}" creado exitosamente.')
            return redirect(self.success_url)
        except ValidationError as e:
            messages.error(self.request, str(e))
            return self.form_invalid(form)


class EventoDetailView(DetailView):
    """Vista para ver los detalles de un evento"""
    template_name = 'eventos/detalle_evento.html'
    context_object_name = 'evento'

    def get_object(self, queryset=None):
        return _obtener_o_404(EventoService.obtener_por_id, self.kwargs.get('pk'), 'Evento no encontrado.')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['participantes'] = self.object.participantes.all()
        context['inscripciones'] = EventoService.obtener_inscripciones(self.object.id)
        context['todos_participantes'] = ParticipanteService.obtener_todos()
        return context


class EventoUpdateView(UpdateView):
    """Vista para actualizar un evento"""
    form_class = EventoForm
    template_name = 'eventos/crear_evento.html'
    success_url = reverse_lazy('eventos:lista_eventos')

    def get_object(self, queryset=None):
        return _obtener_o_404(EventoService.obtener_por_id, self.kwargs.get('pk'), 'Evento no encontrado.')

    def form_valid(self, form):
        try:
            evento_id = self.kwargs.get('pk')
            nombre = form.cleaned_data.get('nombre')
            deporte_id = form.cleaned_data.get('deporte').id if form.cleaned_data.get('deporte') else None
            fecha = form.cleaned_data.get('fecha')
            lugar = form.cleaned_data.get('lugar')
            descripcion = form.cleaned_data.get('descripcion')
            EventoService.actualizar(
                evento_id,
                nombre=nombre,
                deporte_id=deporte_id,
                fecha=fecha,
                lugar=lugar,
                descripcion=descripcion
            )
            messages.success(self.request, 'Evento actualizado exitosamente.')
            return redirect(self.success_url)
        except ValidationError as e:
            messages.error(self.request, str(e))
            return self.form_invalid(form)


class EventoDeleteView(DeleteView):
    """Vista para eliminar un evento"""
    template_name = 'eventos/eliminar_evento.html'
    success_url = reverse_lazy('eventos:lista_eventos')

    def get_object(self, queryset=None):
        return _obtener_o_404(EventoService.obtener_por_id, self.kwargs.get('pk'), 'Evento no encontrado.')

    def form_valid(self, form):
        try:
            evento_id = self.kwargs.get('pk')
            EventoService.eliminar(evento_id)
            messages.success(self.request, 'Evento eliminado exitosamente.')
            return redirect(self.success_url)
        except ValidationError as e:
            messages.error(self.request, str(e))
            return redirect(self.success_url)


@require_POST
def inscribir_participante(request, pk):
    """Inscribir un participante en un evento desde la interfaz web."""
    participante_raw = request.POST.get('participante_id', '').strip()
    numero_inscripcion = request.POST.get('numero_inscripcion', '').strip() or None
    if not participante_raw.isdigit():
        messages.error(request, 'Debe seleccionar un participante válido.')
        return redirect('eventos:detalle_evento', pk=pk)

    try:
        EventoService.inscribir_participante(pk, int(participante_raw), numero_inscripcion)
        messages.success(request, 'Participante inscrito exitosamente.')
    except ValidationError as e:
        messages.error(request, str(e))
    return redirect('eventos:detalle_evento', pk=pk)


@require_POST
def desinscribir_participante(request, pk, participante_id):
    """Desinscribir un participante de un evento desde la interfaz web."""
    try:
        EventoService.desinscribir_participante(pk, participante_id)
        messages.success(request, 'Participante desinscrito exitosamente.')
    except ValidationError as e:
        messages.error(request, str(e))
    return redirect('eventos:detalle_evento', pk=pk)


# ==================== VISTAS PARA EQUIPOS ====================

class EquipoListView(ListView):
    """Vista para listar todos los equipos"""
    template_name = 'eventos/lista_equipos.html'
    context_object_name = 'equipos'

    def get_queryset(self):
        return EquipoService.obtener_todos()


class EquipoCreateView(CreateView):
    """Vista para crear un nuevo equipo"""
    form_class = EquipoForm
    template_name = 'eventos/crear_equipo.html'
    success_url = reverse_lazy('eventos:lista_equipos')

    def form_valid(self, form):
        try:
            nombre = form.cleaned_data['nombre']
            deporte_id = form.cleaned_data['deporte'].id
            ciudad = form.cleaned_data['ciudad']
            fecha_fundacion = form.cleaned_data.get('fecha_fundacion')
            EquipoService.crear(
                nombre=nombre,
                deporte_id=deporte_id,
                ciudad=ciudad,
                fecha_fundacion=fecha_fundacion
            )
            messages.success(self.request, f'Equipo "{nombre}" creado exitosamente.')
            return redirect(self.success_url)
        except ValidationError as e:
            messages.error(self.request, str(e))
            return self.form_invalid(form)


class EquipoDetailView(DetailView):
    """Vista para ver los detalles de un equipo"""
    template_name = 'eventos/detalle_equipo.html'
    context_object_name = 'equipo'

    def get_object(self, queryset=None):
        return _obtener_o_404(EquipoService.obtener_por_id, self.kwargs.get('pk'), 'Equipo no encontrado.')


class EquipoUpdateView(UpdateView):
    """Vista para actualizar un equipo"""
    form_class = EquipoForm
    template_name = 'eventos/crear_equipo.html'
    success_url = reverse_lazy('eventos:lista_equipos')

    def get_object(self, queryset=None):
        return _obtener_o_404(EquipoService.obtener_por_id, self.kwargs.get('pk'), 'Equipo no encontrado.')

    def form_valid(self, form):
        try:
            equipo_id = self.kwargs.get('pk')
            nombre = form.cleaned_data.get('nombre')
            deporte_id = form.cleaned_data.get('deporte').id if form.cleaned_data.get('deporte') else None
            ciudad = form.cleaned_data.get('ciudad')
            fecha_fundacion = form.cleaned_data.get('fecha_fundacion')
            EquipoService.actualizar(
                equipo_id,
                nombre=nombre,
                deporte_id=deporte_id,
                ciudad=ciudad,
                fecha_fundacion=fecha_fundacion
            )
            messages.success(self.request, 'Equipo actualizado exitosamente.')
            return redirect(self.success_url)
        except ValidationError as e:
            messages.error(self.request, str(e))
            return self.form_invalid(form)


class EquipoDeleteView(DeleteView):
    """Vista para eliminar un equipo"""
    template_name = 'eventos/eliminar_equipo.html'
    success_url = reverse_lazy('eventos:lista_equipos')

    def get_object(self, queryset=None):
        return _obtener_o_404(EquipoService.obtener_por_id, self.kwargs.get('pk'), 'Equipo no encontrado.')

    def form_valid(self, form):
        try:
            equipo_id = self.kwargs.get('pk')
            EquipoService.eliminar(equipo_id)
            messages.success(self.request, 'Equipo eliminado exitosamente.')
            return redirect(self.success_url)
        except ValidationError as e:
            messages.error(self.request, str(e))
            return redirect(self.success_url)


# ==================== VISTA PRINCIPAL ====================

def home(request):
    """Vista principal del sistema"""
    context = SistemaService.obtener_resumen()
    return render(request, 'eventos/home.html', context)
