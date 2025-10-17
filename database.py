# database.py
import pymysql
from flask import current_app, g
# No necesitamos check_password_hash si las contraseñas no están hasheadas
# from werkzeug.security import check_password_hash # Comentamos esta línea

def get_db():
    """Obtiene una conexión a la base de datos."""
    if 'db' not in g:
        try:
            g.db = pymysql.connect(
                host='localhost',  # Cambia esto por tu host
                user='root',       # Cambia esto por tu usuario
                password='root',  # Cambia esto por tu contraseña
                database='siget_alpha', # Cambia esto por el nombre de tu base de datos
                cursorclass=pymysql.cursors.DictCursor # Esto hace que los resultados se devuelvan como diccionarios
            )
        except Exception as e:
            current_app.logger.error(f"Error al conectar a la base de datos: {e}")
            raise e
    return g.db

def close_db(e=None):
    """Cierra la conexión a la base de datos si está abierta."""
    db = g.pop('db', None)
    if db is not None:
        db.close()

def init_app(app):
    """Registra las funciones de cierre de conexión con el objeto app."""
    app.teardown_appcontext(close_db)

# --- Funciones para estudiantes ---
def get_all_students():
    """Obtiene todos los estudiantes de la base de datos."""
    db = get_db()
    with db.cursor() as cursor:
        cursor.execute("SELECT * FROM estudiantes ORDER BY apellido, nombre;")
        return cursor.fetchall()

def get_students_by_filters(curso=None, nombre=None):
    """Obtiene estudiantes filtrados por curso y/o nombre/apellido."""
    db = get_db()
    with db.cursor() as cursor:
        query = "SELECT * FROM estudiantes WHERE 1=1"
        params = []
        if curso:
            query += " AND curso = %s"
            params.append(curso)
        if nombre:
            query += " AND (nombre LIKE %s OR apellido LIKE %s)"
            params.extend([f'%{nombre}%', f'%{nombre}%'])
        query += " ORDER BY apellido, nombre;"
        cursor.execute(query, params)
        return cursor.fetchall()

def get_student_by_cedula(cedula):
    """Obtiene un estudiante por su cédula."""
    db = get_db()
    with db.cursor() as cursor:
        cursor.execute("SELECT * FROM estudiantes WHERE cedula = %s;", (cedula,))
        return cursor.fetchone()

def add_student(nombre, apellido, cedula, curso):
    """Agrega un nuevo estudiante a la base de datos."""
    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            "INSERT INTO estudiantes (nombre, apellido, cedula, curso) VALUES (%s, %s, %s, %s);",
            (nombre, apellido, cedula, curso)
        )
    db.commit()

# --- Funciones para docentes ---
def get_docente_by_usuario(usuario):
    """Obtiene un docente por su nombre de usuario."""
    db = get_db()
    with db.cursor() as cursor:
        cursor.execute("SELECT * FROM docente WHERE usuario = %s;", (usuario,))
        return cursor.fetchone()

def get_docente_by_cedula(cedula):
    """Obtiene un docente por su cédula."""
    db = get_db()
    with db.cursor() as cursor:
        cursor.execute("SELECT * FROM docente WHERE cedula = %s;", (cedula,))
        return cursor.fetchone()

def verify_docente_password(usuario, password_plaintext):
    """
    Verifica las credenciales de un docente.
    Busca por usuario o cédula, y compara la contraseña en texto plano.
    """
    docente = get_docente_by_usuario(usuario)
    if not docente:
        docente = get_docente_by_cedula(usuario) # Buscar por cédula si no se encontró por usuario

    if docente and docente.get('clave'): # Verificar que exista y tenga clave
        # Comparar directamente la contraseña introducida con la almacenada en texto plano
        if docente['clave'] == password_plaintext:
            return docente
    return None

# --- Funciones para evaluaciones ---
def get_all_evaluations():
    """Obtiene todas las evaluaciones de la base de datos."""
    db = get_db()
    with db.cursor() as cursor:
        cursor.execute("SELECT * FROM evaluaciones ORDER BY lapso, curso, fecha, evaluacion;")
        return cursor.fetchall()

def get_evaluations_by_filters(curso=None, lapso=None, finalizado=None):
    """Obtiene evaluaciones filtradas por curso, lapso y estado de finalizado."""
    db = get_db()
    with db.cursor() as cursor:
        query = "SELECT * FROM evaluaciones WHERE 1=1"
        params = []
        if curso:
            query += " AND curso = %s"
            params.append(curso)
        if lapso:
            query += " AND lapso = %s"
            params.append(lapso)
        if finalizado is not None: # Puede ser True o False
            query += " AND finalizado = %s"
            params.append(1 if finalizado else 0) # Convertir booleano a entero para MySQL
        query += " ORDER BY lapso, curso, fecha, evaluacion;"
        cursor.execute(query, params)
        return cursor.fetchall()

def add_evaluation(fecha, evaluacion, curso, lapso):
    """Agrega una nueva evaluación a la base de datos."""
    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            "INSERT INTO evaluaciones (fecha, evaluacion, curso, lapso) VALUES (%s, %s, %s, %s);",
            (fecha, evaluacion, curso, lapso)
        )
    db.commit()

def update_evaluation(eval_id, fecha, evaluacion, curso, lapso):
    """Actualiza una evaluación existente."""
    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            "UPDATE evaluaciones SET fecha=%s, evaluacion=%s, curso=%s, lapso=%s WHERE id = %s;",
            (fecha, evaluacion, curso, lapso, eval_id)
        )
    db.commit()

def delete_evaluation(eval_id):
    """Elimina una evaluación y sus calificaciones asociadas."""
    db = get_db()
    with db.cursor() as cursor:
        # Eliminar calificaciones asociadas
        cursor.execute("DELETE FROM calificaciones WHERE id_evaluacion = %s;", (eval_id,))
        # Eliminar la evaluación
        cursor.execute("DELETE FROM evaluaciones WHERE id = %s;", (eval_id,))
    db.commit()

def set_evaluation_finalizado(eval_id, finalizado=True):
    """Actualiza el estado 'finalizado' de una evaluación."""
    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            "UPDATE evaluaciones SET finalizado = %s WHERE id = %s;",
            (1 if finalizado else 0, eval_id) # Convertir booleano a entero para MySQL
        )
    db.commit()

# --- Funciones para calificaciones ---
def get_grades_by_filters(student_id=None, eval_id=None):
    """Obtiene calificaciones filtradas por estudiante y/o evaluación."""
    db = get_db()
    with db.cursor() as cursor:
        query = "SELECT c.*, e.evaluacion, e.fecha, e.lapso, e.curso, e.finalizado, s.nombre, s.apellido, s.cedula FROM calificaciones c JOIN evaluaciones e ON c.id_evaluacion = e.id JOIN estudiantes s ON c.id_estudiante = s.id WHERE 1=1"
        params = []
        if student_id:
            query += " AND c.id_estudiante = %s"
            params.append(student_id)
        if eval_id:
            query += " AND c.id_evaluacion = %s"
            params.append(eval_id)
        query += " ORDER BY s.apellido, s.nombre, e.lapso, e.fecha;"
        cursor.execute(query, params)
        return cursor.fetchall()

def get_grades_for_student_by_lapso(cedula_estudiante, lapso):
    """Obtiene las calificaciones de un estudiante para un lapso específico."""
    db = get_db()
    with db.cursor() as cursor:
        query = """
        SELECT c.calificacion, e.evaluacion, e.fecha
        FROM calificaciones c
        JOIN evaluaciones e ON c.id_evaluacion = e.id
        JOIN estudiantes s ON c.id_estudiante = s.id
        WHERE s.cedula = %s AND e.lapso = %s
        ORDER BY e.fecha;
        """
        cursor.execute(query, (cedula_estudiante, lapso))
        return cursor.fetchall()

def get_grades_for_table_view(lapso=None, curso=None, student_name=None):
    """Obtiene datos para la vista de tabla de calificaciones."""
    db = get_db()
    with db.cursor() as cursor:
        query = """
        SELECT
            s.id AS student_id,
            s.nombre,
            s.apellido,
            s.cedula,
            s.curso,
            e.id AS eval_id,
            e.evaluacion,
            e.fecha,
            e.lapso,
            e.finalizado,
            c.calificacion
        FROM estudiantes s
        LEFT JOIN calificaciones c ON s.id = c.id_estudiante
        LEFT JOIN evaluaciones e ON c.id_evaluacion = e.id
        WHERE 1=1
        """
        params = []
        if lapso:
            query += " AND e.lapso = %s"
            params.append(lapso)
        if curso:
            query += " AND s.curso = %s"
            params.append(curso)
        if student_name:
            query += " AND (s.nombre LIKE %s OR s.apellido LIKE %s)"
            params.extend([f'%{student_name}%', f'%{student_name}%'])
        query += " ORDER BY s.apellido, s.nombre, e.lapso, e.fecha;"
        cursor.execute(query, params)
        return cursor.fetchall()

def add_or_update_grade(eval_id, student_id, grade):
    """Agrega o actualiza una calificación."""
    db = get_db()
    with db.cursor() as cursor:
        # Verificar si ya existe una calificación para esta combinación
        cursor.execute(
            "SELECT id FROM calificaciones WHERE id_evaluacion = %s AND id_estudiante = %s;",
            (eval_id, student_id)
        )
        existing = cursor.fetchone()
        if existing:
            # Actualizar
            cursor.execute(
                "UPDATE calificaciones SET calificacion = %s WHERE id_evaluacion = %s AND id_estudiante = %s;",
                (grade, eval_id, student_id)
            )
        else:
            # Insertar nueva
            cursor.execute(
                "INSERT INTO calificaciones (id_evaluacion, id_estudiante, calificacion) VALUES (%s, %s, %s);",
                (eval_id, student_id, grade)
            )
    db.commit()

def assign_multiple_grades(eval_id, grades_data):
    """
    Asigna múltiples calificaciones para una evaluación específica.
    grades_data: Lista de tuplas (student_id, grade)
    """
    db = get_db()
    with db.cursor() as cursor:
        for student_id, grade in grades_data: # Corregido: usar 'grades_data' y agregar ':'
            # Verificar si ya existe una calificación para esta combinación
            cursor.execute(
                "SELECT id FROM calificaciones WHERE id_evaluacion = %s AND id_estudiante = %s;",
                (eval_id, student_id)
            )
            existing = cursor.fetchone()
            if existing:
                # Actualizar
                cursor.execute(
                    "UPDATE calificaciones SET calificacion = %s WHERE id = %s;",
                    (grade, existing['id'])
                )
            else:
                # Insertar nueva
                cursor.execute(
                    "INSERT INTO calificaciones (id_evaluacion, id_estudiante, calificacion) VALUES (%s, %s, %s);",
                    (eval_id, student_id, grade)
                )
    db.commit()
