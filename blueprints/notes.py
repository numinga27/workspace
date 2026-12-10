"""Blueprint заметок — личные и проектные."""
from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, session
from extensions import db
from models import Note, NoteAttachment, ProjectMember, User, File, Project, Task
from services.attachments import save_attachment, is_allowed, MAX_FILE_SIZE
from decorators import login_required
from utils import check_project_access

bp = Blueprint('notes', __name__)


# ============================================================
#  СТРАНИЦА ЗАМЕТОК
# ============================================================

@bp.route('/notes', defaults={'project_id': None})
@bp.route('/project/<int:project_id>/notes')
@login_required
def list_notes(project_id):
    if project_id and not check_project_access(project_id):
        flash('Нет доступа.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    # Получаем проекты, к которым есть доступ (для выбора при создании проектной заметки)
    user_id = session['user_id']
    user = db.session.get(User, user_id)
    projects = []
    if project_id:
        projects = [db.session.get(Project, project_id)]
    elif user:
        # Супервизор и админ видят все проекты
        if user.role in ('admin', 'supervisor'):
            projects = Project.query.filter_by(is_active=True).all()
        else:
            members = ProjectMember.query.filter_by(user_id=user_id, is_guest=False).all()
            project_ids = [m.project_id for m in members]
            if project_ids:
                projects = Project.query.filter(Project.id.in_(project_ids)).all()

    return render_template('notes.html', project_id=project_id, projects=projects)


# ============================================================
#  API — список заметок
# ============================================================

@bp.route('/api/notes')
@login_required
def api_list_notes():
    project_id = request.args.get('project_id', type=int)
    user_id = session['user_id']

    q = Note.query

    if project_id:
        only_project = request.args.get('only_project_notes') == '1'
        # Если в проекте — показываем:
        # 1. Личные заметки текущего пользователя
        # 2. ВСЕ проектные заметки для этого проекта (видны всем участникам)
        # 3. Заметки к задачам текущего пользователя (если привязаны к его задачам)
        if not check_project_access(project_id):
            return jsonify({'error': 'Нет доступа.'}), 403

        # Собираем ID задач, к которым есть доступ (все задачи проекта)
        task_ids = [t.id for t in Task.query.filter_by(project_id=project_id).all()]

        if only_project:
            # Только проектные заметки (для вкладки в проекте)
            q = q.filter(db.and_(
                Note.project_id == project_id,
                Note.is_private == False,
            ))
        else:
            # Полный список (для страницы заметок)
            q = q.filter(db.or_(
                # Личные текущего пользователя
                db.and_(Note.user_id == user_id, Note.project_id == None, Note.is_private == True),
                # Все проектные для этого проекта (не приватные)
                db.and_(Note.project_id == project_id, Note.is_private == False),
                # Личные заметки к задачам текущего пользователя
                db.and_(Note.user_id == user_id, Note.task_id != None, Note.is_private == True),
                # Заметки к задачам проекта (не приватные)
                db.and_(Note.task_id != None, Note.task_id.in_(task_ids), Note.is_private == False),
            ))
    else:
        # В общем списке — только личные заметки текущего пользователя (project_id IS NULL)
        q = q.filter_by(user_id=user_id).filter_by(project_id=None)

    notes = q.order_by(Note.updated_at.desc()).all()
    result = []
    for n in notes:
        author_data = None
        try:
            author_data = {
                'first_name': n.author.first_name,
                'last_name': n.author.last_name,
            }
        except Exception:
            author_data = {'first_name': 'Удалён', 'last_name': ''}
        result.append({
            'id': n.id,
            'title': n.title or 'Без заголовка',
            'body_preview': (n.body or '')[:100].replace('\n', ' '),
            'updated_at': n.updated_at.strftime('%d.%m.%Y %H:%M'),
            'created_at': n.created_at.strftime('%d.%m.%Y %H:%M'),
            'attachment_count': n.attachments.count(),
            'is_project': n.project_id is not None,
            'project_id': n.project_id,
            'task_id': n.task_id,
            'is_private': n.is_private,
            'author': author_data,
        })
    return jsonify(result)


# ============================================================
#  API — создать заметку
# ============================================================

@bp.route('/api/notes', methods=['POST'])
@login_required
def api_create_note():
    data = request.get_json() or {}
    title = (data.get('title') or '').strip()
    body = (data.get('body') or '').strip()
    note_type = data.get('type', 'personal')  # 'personal', 'project', 'task'
    project_id = data.get('project_id')
    task_id = data.get('task_id')
    is_private = data.get('is_private', False)

    # Если проектная — проверка доступа
    if note_type == 'project':
        if not project_id:
            project_id = request.args.get('project_id', type=int)
        if not project_id:
            return jsonify({'error': 'Укажите проект.'}), 400
        if not check_project_access(project_id):
            return jsonify({'error': 'Нет доступа.'}), 403
    elif note_type == 'task':
        if task_id:
            task = db.session.get(Task, task_id)
            if task and not check_project_access(task.project_id):
                return jsonify({'error': 'Нет доступа.'}), 403
            project_id = task.project_id if task else None
        else:
            return jsonify({'error': 'Укажите задачу.'}), 400
    else:
        project_id = None  # Личная заметка — не привязана к проекту

    note = Note(
        title=title,
        body=body,
        user_id=session['user_id'],
        project_id=project_id,
        task_id=task_id,
        is_private=is_private,
    )
    db.session.add(note)
    db.session.flush()
    db.session.commit()

    return jsonify({
        'success': True,
        'note_id': note.id,
        'is_project': note.project_id is not None,
        'is_private': note.is_private,
    })


@bp.route('/api/notes/<int:note_id>', methods=['PUT'])
@login_required
def api_update_note(note_id):
    note = Note.query.filter_by(id=note_id).first_or_404()

    # Проверка прав на редактирование:
    # - Автор любой заметки
    # - Любой участник проектной заметки (если не приватная)
    is_owner = note.user_id == session['user_id']
    is_project = note.project_id is not None
    has_project_access = check_project_access(note.project_id) if is_project else False
    is_task = note.task_id is not None
    has_task_access = False
    if is_task:
        task = db.session.get(Task, note.task_id)
        if task:
            has_task_access = check_project_access(task.project_id)

    if not is_owner and not has_project_access and not has_task_access:
        return jsonify({'error': 'Нет доступа.'}), 403

    data = request.get_json() or {}
    note.title = (data.get('title') or '').strip()
    note.body = (data.get('body') or '').strip()
    note.updated_at = db.func.now()
    db.session.commit()

    return jsonify({'success': True})


# ============================================================
#  API — удалить заметку
# ============================================================

@bp.route('/api/notes/<int:note_id>', methods=['DELETE'])
@login_required
def api_delete_note(note_id):
    note = Note.query.filter_by(id=note_id).first_or_404()

    # Удаляет автор или любой участник проектной заметки
    is_owner = note.user_id == session['user_id']
    is_project = note.project_id is not None
    has_project_access = check_project_access(note.project_id) if is_project else False
    is_task = note.task_id is not None
    has_task_access = False
    if is_task:
        task = db.session.get(Task, note.task_id)
        if task:
            has_task_access = check_project_access(task.project_id)

    if not is_owner and not has_project_access and not has_task_access:
        return jsonify({'error': 'Нет доступа.'}), 403

    db.session.delete(note)
    db.session.commit()
    return jsonify({'success': True})


# ============================================================
#  API — получить заметку
# ============================================================

@bp.route('/api/notes/<int:note_id>')
@login_required
def api_get_note(note_id):
    note = Note.query.filter_by(id=note_id).first_or_404()

    is_owner = note.user_id == session['user_id']
    is_project = note.project_id is not None
    has_project_access = check_project_access(note.project_id) if is_project else False
    is_task = note.task_id is not None
    has_task_access = False
    if is_task:
        task = db.session.get(Task, note.task_id)
        if task:
            has_task_access = check_project_access(task.project_id)

    if not is_owner and not has_project_access and not has_task_access:
        return jsonify({'error': 'Нет доступа.'}), 403

    author_data = None
    try:
        author_data = {
            'first_name': note.author.first_name,
            'last_name': note.author.last_name,
        }
    except Exception:
        author_data = {'first_name': 'Удалён', 'last_name': ''}

    task_data = None
    if note.task:
        task_data = {
            'id': note.task.id,
            'title': note.task.title,
        }

    return jsonify({
        'id': note.id,
        'title': note.title,
        'body': note.body or '',
        'is_project': note.project_id is not None,
        'project_id': note.project_id,
        'task_id': note.task_id,
        'is_private': note.is_private,
        'author': author_data,
        'task': task_data,
        'attachments': [{
            'id': a.id,
            'original_name': a.original_name,
            'file_type': a.file_type,
            'file_size': a.file_size,
        } for a in note.attachments.all()],
    })


# ============================================================
#  API — получить заметки к задаче (для карточки проекта)
# ============================================================

@bp.route('/api/notes/task/<int:task_id>')
@login_required
def api_task_notes(task_id):
    """Получить все заметки, привязанные к задаче."""
    task = db.session.get(Task, task_id)
    if not task:
        return jsonify({'error': 'Задача не найдена.'}), 404

    if not check_project_access(task.project_id):
        return jsonify({'error': 'Нет доступа.'}), 403

    user_id = session['user_id']

    notes = Note.query.filter_by(task_id=task_id).all()
    result = []
    for n in notes:
        # Показываем:
        # 1. Если пользователь — автор
        # 2. Если заметка не приватная
        # 3. Если заметка приватная но пользователь — автор
        if n.user_id == user_id or not n.is_private:
            author_data = None
            try:
                author_data = {
                    'first_name': n.author.first_name,
                    'last_name': n.author.last_name,
                }
            except Exception:
                author_data = {'first_name': 'Удалён', 'last_name': ''}
            result.append({
                'id': n.id,
                'title': n.title or 'Без заголовка',
                'body': n.body or '',
                'is_private': n.is_private,
                'author': author_data,
                'created_at': n.created_at.strftime('%d.%m.%Y %H:%M'),
            })

    return jsonify(result)


# ============================================================
#  API — создать заметку к задаче
# ============================================================

@bp.route('/api/notes/task/<int:task_id>', methods=['POST'])
@login_required
def api_create_task_note(task_id):
    """Создать заметку, привязанную к задаче."""
    task = db.session.get(Task, task_id)
    if not task:
        return jsonify({'error': 'Задача не найдена.'}), 404

    if not check_project_access(task.project_id):
        return jsonify({'error': 'Нет доступа.'}), 403

    data = request.get_json() or {}
    title = (data.get('title') or '').strip()
    body = (data.get('body') or '').strip()
    is_private = data.get('is_private', False)

    note = Note(
        title=title,
        body=body,
        user_id=session['user_id'],
        project_id=task.project_id,
        task_id=task_id,
        is_private=is_private,
    )
    db.session.add(note)
    db.session.flush()
    db.session.commit()

    return jsonify({
        'success': True,
        'note_id': note.id,
    })


# ============================================================
#  API — прикрепить файл к заметке
# ============================================================

@bp.route('/api/notes/<int:note_id>/attach', methods=['POST'])
@login_required
def api_attach_note(note_id):
    note = Note.query.filter_by(id=note_id).first_or_404()

    is_owner = note.user_id == session['user_id']
    is_project = note.project_id is not None
    has_project_access = check_project_access(note.project_id) if is_project else False
    is_task = note.task_id is not None
    has_task_access = False
    if is_task:
        task = db.session.get(Task, note.task_id)
        if task:
            has_task_access = check_project_access(task.project_id)

    if not is_owner and not has_project_access and not has_task_access:
        return jsonify({'error': 'Нет доступа.'}), 403

    files = request.files.getlist('file')
    for f in files:
        if f and f.filename and is_allowed(f.filename):
            file_record = save_attachment(f, uploaded_by=session['user_id'],
                                          project_id=note.project_id)
            if file_record:
                na = NoteAttachment(
                    note_id=note.id,
                    original_name=f.filename,
                    stored_name=file_record.stored_name,
                    file_size=file_record.file_size,
                    file_type=file_record.file_type,
                    uploaded_by=session['user_id'],
                )
                db.session.add(na)

    db.session.commit()
    return jsonify({'success': True})
