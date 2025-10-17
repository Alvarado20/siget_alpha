# app.py (o el nombre de tu archivo principal de Flask)
from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_wtf import FlaskForm, csrf
from wtforms import StringField, DateField, SelectField, SubmitField, HiddenField, PasswordField
from wtforms.validators import DataRequired, Length
import secrets # Para generar secret_key
# Comentamos esta línea ya que no se usa aquí si las contraseñas no están hasheadas
# from werkzeug.security import check_password_hash, generate_password_hash

# Importar la clase de base de datos
import database

app = Flask(__name__)
app.config['SECRET_KEY'] = secrets.token_hex(16)

# --- Agregar esta línea para que csrf_token esté disponible en las plantillas ---
app.jinja_env.globals['csrf_token'] = csrf.generate_csrf

# Inicializar la conexión a la base de datos
database.init_app(app)

# --- Definición de Formularios con WTForms ---
class LoginForm(FlaskForm):
    user_type = SelectField('Tipo de Usuario',
                            choices=[('student', 'Estudiante'), ('teacher', 'Docente')],
                            validators=[DataRequired()])
    identifier = StringField('Cédula / Usuario', validators=[
        DataRequired(message="Este campo es obligatorio.")
    ])
    password = PasswordField('Contraseña')
    submit = SubmitField('Iniciar Sesión')

    def validate(self, extra_validators=None):
        rv = FlaskForm.validate(self, extra_validators)
        if not rv:
            return False

        if self.user_type.data == 'teacher':
            if not self.password.data or not self.password.data.strip():
                self.password.errors.append('La contraseña es obligatoria para docentes.')
                return False
        return True

class EvaluationForm(FlaskForm):
    # Este formulario es solo para la creación
    fecha = StringField('Fecha', validators=[DataRequired()]) # Cambié a StringField por el formato DD/MM/YYYY
    evaluacion = StringField('Evaluación', validators=[DataRequired(), Length(min=1, max=200)])
    curso = SelectField('Curso', choices=[('5to A', '5to A'), ('5to B', '5to B')], validators=[DataRequired()])
    lapso = SelectField('Lapso', choices=[('1', '1'), ('2', '2'), ('3', '3')], validators=[DataRequired()])
    submit = SubmitField('Guardar Evaluación')

class EditEvaluationForm(FlaskForm):
    # Este formulario es para el modal de edición (no se renderiza directamente)
    edit_fecha = StringField('Fecha', validators=[DataRequired()])
    edit_evaluacion = StringField('Evaluación', validators=[DataRequired(), Length(min=1, max=200)])
    edit_curso = SelectField('Curso', choices=[('5to A', '5to A'), ('5to B', '5to B')], validators=[DataRequired()])
    edit_lapso = SelectField('Lapso', choices=[('1', '1'), ('2', '2'), ('3', '3')], validators=[DataRequired()])
    edit_id = HiddenField('ID', validators=[DataRequired()])
    submit = SubmitField('Guardar Cambios')

class AddGradesForm(FlaskForm):
    # Formulario para seleccionar Curso y Lapso en la sección de agregar calificaciones
    add_curso = SelectField('Curso', choices=[('5to A', '5to A'), ('5to B', '5to B')], validators=[DataRequired()])
    add_lapso = SelectField('Lapso', choices=[('1', '1'), ('2', '2'), ('3', '3')], validators=[DataRequired()])
    submit = SubmitField('Buscar Evaluaciones')

class StudentForm(FlaskForm):
    # Formulario para agregar o editar estudiantes
    cedula = StringField('Cédula', validators=[DataRequired(), Length(min=7, max=10)])
    nombre = StringField('Nombre', validators=[DataRequired(), Length(min=1, max=100)])
    apellido = StringField('Apellido', validators=[DataRequired(), Length(min=1, max=100)])
    curso = SelectField('Curso', choices=[('5to A', '5to A'), ('5to B', '5to B')], validators=[DataRequired()])
    submit = SubmitField('Guardar Estudiante')

# --- Rutas ---
@app.route('/', methods=['GET', 'POST'])
def index():
    form = LoginForm()
    if form.validate_on_submit():
        user_type = form.user_type.data
        identifier = form.identifier.data
        password = form.password.data

        login_successful = False
        user_info = None

        if user_type == 'student':
            # Buscar estudiante por cédula en la base de datos
            student = database.get_student_by_cedula(identifier)
            if student:
                # Para estudiantes, no hay contraseña en este modelo simple
                # Se asume que la cédula es suficiente para identificar al usuario
                # En una implementación real, probablemente tendrías una contraseña o un sistema de tokens
                user_info = {'name': f"{student['nombre']} {student['apellido']}"} # Nombre para mostrar
                login_successful = True
            else:
                flash('Cédula de estudiante no encontrada.', 'error')

        elif user_type == 'teacher':
            # Verificar credenciales de docente usando la base de datos
            teacher = database.verify_docente_password(identifier, password)
            if teacher:
                user_info = {'name': f"{teacher['nombre']} {teacher['apellido']}"} # Nombre para mostrar
                login_successful = True
            else:
                # Opción para credenciales admin - admin (solo para pruebas, no usar en producción)
                if identifier == 'admin' and password == 'admin':
                    user_info = {'name': 'Administrador'}
                    login_successful = True
                else:
                    flash('Usuario o contraseña de docente incorrectos.', 'error')

        if login_successful:
            session['user_type'] = user_type
            session['identifier'] = identifier
            session['user_name'] = user_info['name']
            flash(f'Bienvenido, {user_info["name"]}!', 'success')

            if user_type == 'student':
                return redirect(url_for('student_dashboard'))
            elif user_type == 'teacher':
                return redirect(url_for('teacher_dashboard'))

    return render_template('index.html', form=form)

@app.route('/dashboard/estudiante')
def student_dashboard():
    if 'user_type' not in session or session['user_type'] != 'student':
        flash('Acceso no autorizado.', 'error')
        return redirect(url_for('index'))

    cedula = session.get('identifier')
    # Buscar las calificaciones del estudiante logueado usando la cédula desde la base de datos
    lapsos_con_promedio = {}
    for lapso_num in ['1', '2', '3']: # Iterar por los lapsos
        grades_data = database.get_grades_for_student_by_lapso(cedula, lapso_num)
        if grades_data:
            notas = [eval['calificacion'] for eval in grades_data]
            promedio_bruto = sum(notas) / len(notas)
            # Aplicar regla de redondeo: si la parte decimal es >= 0.50, redondear hacia arriba, sino hacia abajo
            import math
            if promedio_bruto >= 0:
                if promedio_bruto - math.floor(promedio_bruto) >= 0.50:
                    promedio_final = math.ceil(promedio_bruto)
                else:
                    promedio_final = math.floor(promedio_bruto)
            else: # Para promedios negativos, aunque no debería ocurrir aquí
                if math.ceil(promedio_bruto) - promedio_bruto >= 0.50:
                    promedio_final = math.floor(promedio_bruto)
                else:
                    promedio_final = math.ceil(promedio_bruto)
        else:
            promedio_final = 0
        lapsos_con_promedio[int(lapso_num)] = {
            'evaluaciones': grades_data,
            'promedio': promedio_final # Este es el valor que se pasa a la plantilla
        }

    return render_template('student_dashboard.html',
                           user_name=session.get('user_name'),
                           lapsos=lapsos_con_promedio)
@app.route('/dashboard/docente')
def teacher_dashboard():
    if 'user_type' not in session or session['user_type'] != 'teacher':
        flash('Acceso no autorizado.', 'error')
        return redirect(url_for('index'))
    return render_template('teacher_dashboard.html', user_name=session.get('user_name'))

@app.route('/docente/evaluaciones', methods=['GET', 'POST'])
def teacher_evaluations():
    if 'user_type' not in session or session['user_type'] != 'teacher':
        flash('Acceso no autorizado.', 'error')
        return redirect(url_for('index'))

    form = EvaluationForm()

    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'create':
            if form.validate_on_submit():
                database.add_evaluation(
                    form.fecha.data,
                    form.evaluacion.data,
                    form.curso.data,
                    form.lapso.data
                )
                flash('Evaluación agregada exitosamente.', 'success')
                return redirect(url_for('teacher_evaluations'))

        elif action == 'update':
            eval_id = request.form.get('edit_id', type=int)
            fecha = request.form.get('edit_fecha')
            evaluacion = request.form.get('edit_evaluacion')
            curso = request.form.get('edit_curso')
            lapso = request.form.get('edit_lapso')

            if eval_id and fecha and evaluacion and curso and lapso:
                database.update_evaluation(eval_id, fecha, evaluacion, curso, lapso)
                flash('Evaluación actualizada exitosamente.', 'info')
            else:
                flash('Datos incompletos para la actualización.', 'error')

        elif action == 'delete':
            eval_id = request.form.get('eval_id', type=int)
            if eval_id:
                database.delete_evaluation(eval_id)
                flash('Evaluación eliminada exitosamente.', 'warning')
            else:
                flash('ID de evaluación no proporcionado.', 'error')

        return redirect(url_for('teacher_evaluations'))

    # Obtener evaluaciones desde la base de datos
    evaluations = database.get_all_evaluations()
    return render_template('evaluations.html', evaluations=evaluations, form=form, user_name=session.get('user_name'))

@app.route('/docente/calificaciones', methods=['GET', 'POST'])
def teacher_grades():
    if 'user_type' not in session or session['user_type'] != 'teacher':
        flash('Acceso no autorizado.', 'error')
        return redirect(url_for('index'))

    # Obtener filtros de la solicitud GET o POST
    filter_lapso = request.args.get('lapso', '') or request.form.get('lapso', '')
    filter_curso = request.args.get('curso', '')
    filter_student = request.args.get('student', '')

    # Aplicar filtro por defecto para Lapso 1 si no se ha filtrado por lapso aún (ni en GET ni en POST)
    if not filter_lapso:
        filter_lapso = '1'

    # Obtener estudiantes filtrados (por curso o nombre)
    # Esta es la lista base de estudiantes que deben aparecer en la tabla
    all_filtered_students = database.get_students_by_filters(curso=filter_curso, nombre=filter_student)

    # Obtener *todas* las evaluaciones que coincidan con los filtros de lapso y curso
    # para poder calcular promedios y mostrar columnas
    evaluations_for_table = database.get_evaluations_by_filters(lapso=filter_lapso, curso=filter_curso)

    # Obtener *todas* las calificaciones que coincidan con los filtros aplicados (estudiantes y evaluaciones)
    # Esto puede incluir calificaciones de otros lapsos/evaluaciones si no se filtra estrictamente por lapso/curso aquí
    # pero la lógica de agrupación las filtrará
    all_grades_for_table = database.get_grades_by_filters()

    # Agrupar calificaciones por estudiante y evaluación para acceso rápido
    grades_dict = {}
    for grade_row in all_grades_for_table:
        student_id = grade_row['id_estudiante']
        eval_id = grade_row['id_evaluacion']
        if student_id not in grades_dict:
            grades_dict[student_id] = {}
        grades_dict[student_id][eval_id] = grade_row['calificacion']

    # Procesar datos para la tabla (agrupar por estudiante)
    table_rows = []
    for student in all_filtered_students:
        student_id = student['id']
        student_evaluations_data = {}
        total_grade = 0
        grade_count = 0

        # Iterar sobre las evaluaciones que deben aparecer en la tabla
        for eval_row in evaluations_for_table:
            eval_id = eval_row['id']
            calificacion = grades_dict.get(student_id, {}).get(eval_id)

            student_evaluations_data[eval_id] = {
                'evaluacion': eval_row['evaluacion'],
                'fecha': eval_row['fecha'],
                'calificacion': calificacion,
                'finalizado': eval_row['finalizado']
            }

            # Acumular para el promedio si la calificación no es None
            if calificacion is not None:
                total_grade += calificacion
                grade_count += 1

        # Calcular promedio para este estudiante y este lapso/filtro
        avg_grade = (total_grade / grade_count) if grade_count > 0 else 0
        # Aplicar regla de redondeo: si la parte decimal es >= 0.50, redondear hacia arriba, sino hacia abajo
        import math
        if avg_grade >= 0:
            if avg_grade - math.floor(avg_grade) >= 0.50:
                avg_grade_final = math.ceil(avg_grade)
            else:
                avg_grade_final = math.floor(avg_grade)
        else: # Para promedios negativos, aunque no debería ocurrir aquí
            if math.ceil(avg_grade) - avg_grade >= 0.50:
                avg_grade_final = math.floor(avg_grade)
            else:
                avg_grade_final = math.ceil(avg_grade)

        # Convertir el diccionario de evaluaciones en una lista para la plantilla
        # y ordenarla si es necesario (por fecha, evaluacion, etc.)
        evaluaciones_list = []
        for eval_id, eval_info in student_evaluations_data.items():
            evaluaciones_list.append({
                'eval_id': eval_id,
                'evaluacion': eval_info['evaluacion'],
                'fecha': eval_info['fecha'],
                'calificacion': eval_info['calificacion'],
                'finalizado': eval_info['finalizado']
            })
        # Opcional: Ordenar evaluaciones_list aquí si es necesario
        evaluaciones_list.sort(key=lambda x: x['fecha']) # Ejemplo: ordenar por fecha

        table_rows.append({
            'student': student,
            'lapso': filter_lapso, # El lapso que se está filtrando
            'curso': student['curso'], # Curso del estudiante
            'grades': evaluaciones_list, # Pasar la lista, no el diccionario
            'avg_grade': avg_grade_final,
        })

    # Formulario y datos para la sección de agregar calificaciones
    add_form = AddGradesForm()
    available_evaluations = []
    students_for_eval = []
    selected_eval_id = None # Para saber qué evaluación se está calificando

    # Manejar acciones POST para agregar/editar calificaciones
    if request.method == 'POST':
        action = request.form.get('action')

        # --- Manejar el envío del formulario de búsqueda de evaluaciones ---
        if 'add_curso' in request.form and 'add_lapso' in request.form:
            # Asegurarse de que NO sea la acción de asignar calificaciones
            if action != 'assign_grades':
                temp_form = AddGradesForm(formdata=request.form)
                if temp_form.validate():
                    # Si el formulario de búsqueda es válido, obtenemos las evaluaciones
                    selected_curso = temp_form.add_curso.data
                    selected_lapso = temp_form.add_lapso.data
                    available_evaluations = database.get_evaluations_by_filters(curso=selected_curso, lapso=selected_lapso)
                    students_for_eval = database.get_students_by_filters(curso=selected_curso)
                else:
                    # Si no es válido, limpiar variables
                    available_evaluations = []
                    students_for_eval = []
                # No redirigir aquí, solo actualizar las variables locales para la plantilla
                # La página se renderizará con los resultados del formulario de búsqueda

        # --- Manejar la acción de asignar calificaciones ---
        elif action == 'assign_grades':
            eval_id = request.form.get('eval_id', type=int)
            if eval_id:
                # Obtener estudiantes del curso de la evaluación
                eval_info = next((e for e in database.get_all_evaluations() if e['id'] == eval_id), None)
                if eval_info:
                    students_for_eval = database.get_students_by_filters(curso=eval_info['curso'])
                    grades_to_assign = []
                    for student in students_for_eval:
                        grade_key = f"grade_student_{student['id']}"
                        new_grade = request.form.get(grade_key, type=float)
                        if new_grade is not None:
                            grades_to_assign.append((student['id'], new_grade))
                    if grades_to_assign:
                        database.assign_multiple_grades(eval_id, grades_to_assign)
                        # Marcar la evaluación como finalizada
                        database.set_evaluation_finalizado(eval_id, finalizado=True)
                        flash('Calificaciones asignadas y evaluación marcada como finalizada.', 'success')
                else:
                    flash('Evaluación no encontrada.', 'error')
            else:
                flash('ID de evaluación no proporcionado.', 'error')
            # Redirigir después de asignar calificaciones para evitar reenvío
            params = {}
            if filter_lapso: params['lapso'] = filter_lapso
            if filter_curso: params['curso'] = filter_curso
            if filter_student: params['student'] = filter_student
            return redirect(url_for('teacher_grades', **params))

        # --- Manejar la acción de actualizar una calificación específica ---
        elif action == 'update_grade':
            eval_id = request.form.get('eval_id', type=int)
            student_id = request.form.get('student_id', type=int)
            new_grade = request.form.get('grade', type=float)

            if eval_id and student_id and new_grade is not None:
                database.add_or_update_grade(eval_id, student_id, new_grade)
                flash('Calificación actualizada exitosamente.', 'info')
            else:
                flash('Datos incompletos para la actualización de calificación.', 'error')
            # Redirigir después de actualizar para evitar reenvío
            params = {}
            if filter_lapso: params['lapso'] = filter_lapso
            if filter_curso: params['curso'] = filter_curso
            if filter_student: params['student'] = filter_student
            return redirect(url_for('teacher_grades', **params))

    # Si llegamos aquí, es porque:
    # 1. Es un GET request (carga inicial o con filtros)
    # 2. Es un POST request donde se envió el formulario de búsqueda y se procesó arriba
    # 3. Es un POST request donde se realizó una acción (assign_grades o update_grade) y se redirigió
    # En el caso 2, 'available_evaluations' y 'students_for_eval' ya están definidas arriba.
    # En los casos 1 y 3, se renderiza la página con los filtros actuales (o sin filtros si no hay) y sin evaluaciones/secciones de asignación específicas.
    # Inicializamos las variables si no fueron definidas por el formulario de búsqueda
    if 'available_evaluations' not in locals():
        available_evaluations = []
    if 'students_for_eval' not in locals():
        students_for_eval = []

    return render_template('grades.html',
                           user_name=session.get('user_name'),
                           table_rows=table_rows, # Ahora debería contener todos los estudiantes filtrados
                           students=database.get_all_students(),
                           courses=['5to A', '5to B'],
                           lapsos=['1', '2', '3'],
                           filter_lapso=filter_lapso,
                           filter_curso=filter_curso,
                           filter_student=filter_student,
                           add_form=add_form,
                           available_evaluations=available_evaluations,
                           students_for_eval=students_for_eval,
                           selected_eval_id=selected_eval_id)
@app.route('/docente/estudiantes', methods=['GET', 'POST'])
def teacher_students():
    if 'user_type' not in session or session['user_type'] != 'teacher':
        flash('Acceso no autorizado.', 'error')
        return redirect(url_for('index'))

    form = StudentForm()

    # Obtener filtros de la solicitud GET
    filter_curso = request.args.get('curso', '')
    filter_name = request.args.get('nombre', '') # Filtrar por nombre o apellido

    # Filtrar estudiantes desde la base de datos
    filtered_students = database.get_students_by_filters(curso=filter_curso, nombre=filter_name)

    # Manejar acción de agregar estudiante
    if request.method == 'POST' and form.validate_on_submit():
        # Verificar si la cédula ya existe
        cedula_existente = database.get_student_by_cedula(form.cedula.data)
        if cedula_existente:
            flash('La cédula ya está registrada para otro estudiante.', 'error')
        else:
            database.add_student(
                form.nombre.data,
                form.apellido.data,
                form.cedula.data,
                form.curso.data
            )
            flash('Estudiante agregado exitosamente.', 'success')
            # Limpiar el formulario después de agregar
            form.cedula.data = ''
            form.nombre.data = ''
            form.apellido.data = ''
            form.curso.data = '5to A' # Valor por defecto
            # Redirigir para evitar reenvío de formulario en recarga
            return redirect(url_for('teacher_students'))

    return render_template('students.html',
                           user_name=session.get('user_name'),
                           students=filtered_students,
                           form=form,
                           filter_curso=filter_curso,
                           filter_name=filter_name,
                           courses=['5to A', '5to B'])

@app.route('/docente/reportes')
def teacher_reports():
    if 'user_type' not in session or session['user_type'] != 'teacher':
        flash('Acceso no autorizado.', 'error')
        return redirect(url_for('index'))
    return "<h1>Generación de Reportes</h1><p>Aquí se generan los reportes.</p><a href='/dashboard/docente'>Volver al Dashboard</a>"

@app.route('/logout')
def logout():
    session.clear()
    flash('Sesión cerrada exitosamente.', 'info')
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)