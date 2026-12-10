from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify, send_file, current_app as app
import os
import uuid
from sqlalchemy import text as sql_text

from extensions import db
from models import User, Supplier, Project, SubcontractorEquipment, SubcontractorFile
from decorators import login_required
from utils import get_user_projects, get_available_suppliers, is_privileged

bp = Blueprint('suppliers', __name__)


# ============================================================
#  ХЕЛПЕРЫ
# ============================================================

def _log(action, supplier, details=None):
    """Безопасно пишет действие в журнал."""
    try:
        from services.audit import log_action
        log_action(action,
                   target_type='subcontractor' if (supplier and supplier.is_subcontractor) else 'supplier',
                   target_id=supplier.id if supplier else None,
                   target_name=supplier.name if supplier else None,
                   details=details)
    except Exception as e:
        print(f'⚠️ Ошибка логирования {action}: {e}')


def _can_view_supplier(user, supplier_id):
    """Проверяет, может ли пользователь видеть карточку поставщика/субподрядчика."""
    if is_privileged(user):
        return True

    for member in user.projects:
        if member.project.supplier_id == supplier_id:
            return True
        for sub in member.project.subcontractors:
            if sub.id == supplier_id:
                return True

    bound_as_supplier = Project.query.filter(Project.supplier_id == supplier_id).first()
    bound_as_subcontractor = Supplier.query.filter_by(id=supplier_id).first()
    if bound_as_subcontractor:
        bound_m2m = bound_as_subcontractor.subcontracted_projects.count() > 0
    else:
        bound_m2m = False

    if not bound_as_supplier and not bound_m2m:
        return True

    return False


def _can_edit_supplier(user, supplier_id):
    """Проверяет, может ли пользователь редактировать поставщика/субподрядчика."""
    if is_privileged(user):
        return True

    for member in user.projects:
        if member.project.supplier_id == supplier_id:
            return True
        for sub in member.project.subcontractors:
            if sub.id == supplier_id:
                return True

    return False


def _get_suppliers_by_type(user, supplier_type):
    """Возвращает список поставщиков или субподрядчиков для пользователя."""
    all_available = get_available_suppliers(user)
    return [s for s in all_available if s.supplier_type == supplier_type]


# ============================================================
#  СПИСОК: ГРУППА КОМПАНИЙ АМ СТАНКО (поставщики)
# ============================================================

@bp.route('/suppliers')
@login_required
def suppliers_list():
    user = User.query.get(session['user_id'])
    suppliers = _get_suppliers_by_type(user, 'supplier')

    return render_template('suppliers.html',
                           suppliers=suppliers,
                           user=user,
                           page_type='supplier',
                           page_title='Группа компаний АМ Станко',
                           page_icon='bi-people-fill',
                           page_color='primary',
                           create_url=url_for('suppliers.create_supplier'),
                           view_url_endpoint='suppliers.view_supplier',
                           edit_url_endpoint='suppliers.edit_supplier',
                           projects=get_user_projects(user))


# ============================================================
#  СПИСОК: СУБПОДРЯДЧИКИ
# ============================================================

@bp.route('/subcontractors')
@login_required
def subcontractors_list():
    user = User.query.get(session['user_id'])
    subcontractors = _get_suppliers_by_type(user, 'subcontractor')

    return render_template('suppliers.html',
                           suppliers=subcontractors,
                           user=user,
                           page_type='subcontractor',
                           page_title='Субподрядчики',
                           page_icon='bi-person-badge',
                           page_color='info',
                           create_url=url_for('suppliers.create_subcontractor'),
                           view_url_endpoint='suppliers.view_subcontractor',
                           edit_url_endpoint='suppliers.edit_subcontractor',
                           projects=get_user_projects(user))


# ============================================================
#  СОЗДАНИЕ: ГРУППА КОМПАНИЙ АМ СТАНКО (поставщик)
# ============================================================

@bp.route('/supplier/create', methods=['GET', 'POST'])
@login_required
def create_supplier():
    return _create_supplier_internal(supplier_type='supplier')


# ============================================================
#  СОЗДАНИЕ: СУБПОДРЯДЧИК
# ============================================================

@bp.route('/subcontractor/create', methods=['GET', 'POST'])
@login_required
def create_subcontractor():
    return _create_supplier_internal(supplier_type='subcontractor')


def _create_supplier_internal(supplier_type):
    """Общая логика создания поставщика/субподрядчика."""
    user = User.query.get(session['user_id'])
    is_sub = supplier_type == 'subcontractor'

    if request.method == 'POST':
        name = (request.form.get('name') or '').strip()

        # ← Проверка на дубликат по имени + типу (регистронезависимо)
        existing = Supplier.query.filter(
            db.func.lower(Supplier.name) == name.lower(),
            Supplier.supplier_type == supplier_type,
        ).first()

        if existing:
            label = 'Субподрядчик' if is_sub else 'Компания группы'
            flash(f'{label} «{existing.name}» уже есть в базе. Измените название.', 'danger')
            return render_template('create_supplier.html',
                                   user=user,
                                   page_type=supplier_type,
                                   page_title=(
                                       'Новый субподрядчик' if is_sub
                                       else 'Новая компания группы'
                                   ),
                                   page_icon='bi-person-badge' if is_sub else 'bi-people-fill',
                                   page_color='info' if is_sub else 'primary',
                                   list_url=(
                                       url_for('suppliers.subcontractors_list') if is_sub
                                       else url_for('suppliers.suppliers_list')
                                   ),
                                   projects=get_user_projects(user))

        supplier = Supplier(
            name=name,
            inn=request.form.get('inn'),
            contact_person=request.form.get('contact_person'),
            phone=request.form.get('phone'),
            email=request.form.get('email'),
            address=request.form.get('address'),
            supplier_type=supplier_type,
        )
        db.session.add(supplier)
        db.session.commit()

        # ← Логируем создание
        action = 'create_subcontractor' if is_sub else 'create_supplier'
        _log(action, supplier)

        label = 'Субподрядчик' if is_sub else 'Компания группы'
        flash(f'{label} добавлен!', 'success')

        next_url = request.form.get('next') or request.referrer
        if not next_url:
            next_url = url_for('suppliers.subcontractors_list') if is_sub else url_for('suppliers.suppliers_list')
        return redirect(next_url)

    return render_template('create_supplier.html',
                           user=user,
                           page_type=supplier_type,
                           page_title=(
                               'Новый субподрядчик' if is_sub
                               else 'Новая компания группы'
                           ),
                           page_icon='bi-person-badge' if is_sub else 'bi-people-fill',
                           page_color='info' if is_sub else 'primary',
                           list_url=(
                               url_for('suppliers.subcontractors_list') if is_sub
                               else url_for('suppliers.suppliers_list')
                           ),
                           projects=get_user_projects(user))


# ============================================================
#  ПРОСМОТР: ГРУППА КОМПАНИЙ АМ СТАНКО (поставщик)
# ============================================================

@bp.route('/supplier/<int:supplier_id>')
@login_required
def view_supplier(supplier_id):
    return _view_supplier_internal(supplier_id)


# ============================================================
#  ПРОСМОТР: СУБПОДРЯДЧИК
# ============================================================

@bp.route('/subcontractor/<int:supplier_id>')
@login_required
def view_subcontractor(supplier_id):
    return _view_supplier_internal(supplier_id)


def _view_supplier_internal(supplier_id):
    """Общая логика просмотра карточки поставщика/субподрядчика."""
    user = User.query.get(session['user_id'])
    supplier = Supplier.query.get_or_404(supplier_id)
    is_sub = supplier.is_subcontractor

    if not _can_view_supplier(user, supplier_id):
        flash('Нет доступа.', 'danger')
        if is_sub:
            return redirect(url_for('suppliers.subcontractors_list'))
        return redirect(url_for('suppliers.suppliers_list'))

    return render_template('supplier_detail.html',
                           supplier=supplier,
                           user=user,
                           is_subcontractor=is_sub,
                           page_title=(
                               'Субподрядчик' if is_sub
                               else 'Группа компаний АМ Станко'
                           ),
                           page_icon='bi-person-badge' if is_sub else 'bi-people-fill',
                           page_color='info' if is_sub else 'primary',
                           list_url=(
                               url_for('suppliers.subcontractors_list') if is_sub
                               else url_for('suppliers.suppliers_list')
                           ),
                           edit_url=(
                               url_for('suppliers.edit_subcontractor', supplier_id=supplier.id)
                               if is_sub
                               else url_for('suppliers.edit_supplier', supplier_id=supplier.id)
                           ),
                           projects=get_user_projects(user))


# ============================================================
#  РЕДАКТИРОВАНИЕ: ГРУППА КОМПАНИЙ АМ СТАНКО (поставщик)
# ============================================================

@bp.route('/supplier/<int:supplier_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_supplier(supplier_id):
    return _edit_supplier_internal(supplier_id)


# ============================================================
#  РЕДАКТИРОВАНИЕ: СУБПОДРЯДЧИК
# ============================================================

@bp.route('/subcontractor/<int:supplier_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_subcontractor(supplier_id):
    return _edit_supplier_internal(supplier_id)


def _edit_supplier_internal(supplier_id):
    """Общая логика редактирования поставщика/субподрядчика."""
    user = User.query.get(session['user_id'])
    supplier = Supplier.query.get_or_404(supplier_id)
    is_sub = supplier.is_subcontractor

    if not _can_edit_supplier(user, supplier_id):
        flash('Нет прав на редактирование.', 'danger')
        if is_sub:
            return redirect(url_for('suppliers.subcontractors_list'))
        return redirect(url_for('suppliers.suppliers_list'))

    if request.method == 'POST':
        new_name = (request.form.get('name') or '').strip()

        # ← Проверка на дубликат (исключая текущего)
        existing = Supplier.query.filter(
            db.func.lower(Supplier.name) == new_name.lower(),
            Supplier.supplier_type == supplier.supplier_type,
            Supplier.id != supplier.id,
        ).first()

        if existing:
            flash(f'«{existing.name}» уже есть в базе. Измените название.', 'danger')
            return render_template('edit_supplier.html',
                                   supplier=supplier,
                                   user=user,
                                   is_subcontractor=is_sub,
                                   page_title=(
                                       'Редактирование субподрядчика' if is_sub
                                       else 'Редактирование компании группы'
                                   ),
                                   page_icon='bi-person-badge' if is_sub else 'bi-people-fill',
                                   page_color='info' if is_sub else 'primary',
                                   view_url=(
                                       url_for('suppliers.view_subcontractor', supplier_id=supplier.id)
                                       if is_sub
                                       else url_for('suppliers.view_supplier', supplier_id=supplier.id)
                                   ),
                                   projects=get_user_projects(user))

        old_name = supplier.name

        supplier.name = new_name
        supplier.inn = request.form.get('inn')
        supplier.contact_person = request.form.get('contact_person')
        supplier.phone = request.form.get('phone')
        supplier.email = request.form.get('email')
        supplier.address = request.form.get('address')
        db.session.commit()

        # ← Логируем изменение
        action = 'edit_subcontractor' if is_sub else 'edit_supplier'
        details = None
        if old_name != new_name:
            details = f'Переименован: «{old_name}» → «{new_name}»'
        _log(action, supplier, details=details)

        label = 'Субподрядчик' if is_sub else 'Компания группы'
        flash(f'{label} обновлён!', 'success')

        if is_sub:
            return redirect(url_for('suppliers.view_subcontractor', supplier_id=supplier.id))
        return redirect(url_for('suppliers.view_supplier', supplier_id=supplier.id))

    return render_template('edit_supplier.html',
                           supplier=supplier,
                           user=user,
                           is_subcontractor=is_sub,
                           page_title=(
                               'Редактирование субподрядчика' if is_sub
                               else 'Редактирование компании группы'
                           ),
                           page_icon='bi-person-badge' if is_sub else 'bi-people-fill',
                           page_color='info' if is_sub else 'primary',
                           view_url=(
                               url_for('suppliers.view_subcontractor', supplier_id=supplier.id)
                               if is_sub
                               else url_for('suppliers.view_supplier', supplier_id=supplier.id)
                           ),
                           projects=get_user_projects(user))


# ============================================================
#  УДАЛЕНИЕ: ГРУППА КОМПАНИЙ АМ СТАНКО (поставщик)
# ============================================================

@bp.route('/supplier/<int:supplier_id>/delete', methods=['POST'])
@login_required
def delete_supplier(supplier_id):
    return _delete_supplier_internal(supplier_id)


# ============================================================
#  УДАЛЕНИЕ: СУБПОДРЯДЧИК
# ============================================================

@bp.route('/subcontractor/<int:supplier_id>/delete', methods=['POST'])
@login_required
def delete_subcontractor(supplier_id):
    return _delete_supplier_internal(supplier_id)


def _delete_supplier_internal(supplier_id):
    """Общая логика удаления поставщика/субподрядчика."""
    from models import Task
    user = User.query.get(session['user_id'])
    supplier = Supplier.query.get_or_404(supplier_id)
    is_sub = supplier.is_subcontractor

    if not _can_edit_supplier(user, supplier_id):
        flash('Нет прав на удаление.', 'danger')
        if is_sub:
            return redirect(url_for('suppliers.subcontractors_list'))
        return redirect(url_for('suppliers.suppliers_list'))

    # Проверка 1: привязан к проектам?
    as_supplier = Project.query.filter_by(supplier_id=supplier_id).count()

    if is_sub:
        as_subcontractor = supplier.subcontracted_projects.count()
    else:
        from models import Project as P
        as_subcontractor = P.query.filter_by(subcontractor_id=supplier_id).count()

    if as_supplier > 0 or as_subcontractor > 0:
        parts = []
        if as_supplier:
            parts.append(f'поставщик в {as_supplier} проект(ах)')
        if as_subcontractor:
            parts.append(f'субподрядчик в {as_subcontractor} проект(ах)')
        flash(f'Нельзя удалить: он указан как {" и ".join(parts)}.', 'danger')
        if is_sub:
            return redirect(url_for('suppliers.view_subcontractor', supplier_id=supplier_id))
        return redirect(url_for('suppliers.view_supplier', supplier_id=supplier_id))

    # Проверка 2: контакты назначены на задачи?
    contact_user_ids = [c.user_id for c in supplier.contacts if c.user_id]
    if contact_user_ids:
        assigned_tasks = Task.query.filter(Task.assigned_to.in_(contact_user_ids)).count()
        if assigned_tasks > 0:
            flash(f'Нельзя удалить: его контакты назначены на {assigned_tasks} задач(и).', 'danger')
            if is_sub:
                return redirect(url_for('suppliers.view_subcontractor', supplier_id=supplier_id))
            return redirect(url_for('suppliers.view_supplier', supplier_id=supplier_id))

    # ← Логируем удаление ДО физического удаления
    name = supplier.name
    action = 'delete_subcontractor' if is_sub else 'delete_supplier'
    _log(action, supplier, details=f'Удалён «{name}»')

    db.session.delete(supplier)
    db.session.commit()

    label = 'Субподрядчик' if is_sub else 'Компания группы'
    flash(f'{label} «{name}» удалён.', 'success')

    if is_sub:
        return redirect(url_for('suppliers.subcontractors_list'))
    return redirect(url_for('suppliers.suppliers_list'))


# ============================================================
#  ОБОРУДОВАНИЕ СУБПОДРЯДЧИКОВ
# ============================================================

@bp.route('/subcontractor/<int:supplier_id>/equipment', methods=['POST'])
@login_required
def add_equipment(supplier_id):
    """Добавить оборудование субподрядчика."""
    user = User.query.get(session['user_id'])
    supplier = Supplier.query.get_or_404(supplier_id)

    if not supplier.is_subcontractor:
        flash('Оборудование можно добавлять только для субподрядчиков.', 'warning')
        return redirect(url_for('suppliers.subcontractors_list'))

    if not _can_edit_supplier(user, supplier_id):
        flash('Нет прав.', 'danger')
        return redirect(url_for('suppliers.view_subcontractor', supplier_id=supplier_id))

    name = (request.form.get('name') or '').strip()
    equipment_type = request.form.get('equipment_type', 'other')
    description = (request.form.get('description') or '').strip()
    specifications = (request.form.get('specifications') or '').strip()

    if not name:
        flash('Укажите название оборудования.', 'warning')
        return redirect(url_for('suppliers.view_subcontractor', supplier_id=supplier_id))

    equip = SubcontractorEquipment(
        supplier_id=supplier_id,
        name=name,
        equipment_type=equipment_type,
        description=description,
        specifications=specifications,
        uploaded_by=user.id,
    )
    db.session.add(equip)
    db.session.commit()

    flash('Оборудование добавлено!', 'success')
    return redirect(url_for('suppliers.view_subcontractor', supplier_id=supplier_id))


@bp.route('/subcontractor-equipment/<int:equip_id>/edit', methods=['POST'])
@login_required
def edit_equipment(equip_id):
    """Редактировать оборудование."""
    equip = db.session.get(SubcontractorEquipment, equip_id)
    if not equip:
        flash('Оборудование не найдено.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    supplier = equip.supplier
    user = User.query.get(session['user_id'])

    if not _can_edit_supplier(user, supplier.id):
        flash('Нет прав.', 'danger')
        return redirect(url_for('suppliers.view_subcontractor', supplier_id=supplier.id))

    equip.name = (request.form.get('name') or '').strip()
    equip.equipment_type = request.form.get('equipment_type', 'other')
    equip.description = (request.form.get('description') or '').strip()
    equip.specifications = (request.form.get('specifications') or '').strip()
    db.session.commit()

    flash('Оборудование обновлено!', 'success')
    return redirect(url_for('suppliers.view_subcontractor', supplier_id=supplier.id))


@bp.route('/subcontractor-equipment/<int:equip_id>/delete', methods=['POST'])
@login_required
def delete_equipment(equip_id):
    """Удалить оборудование."""
    equip = db.session.get(SubcontractorEquipment, equip_id)
    if not equip:
        flash('Оборудование не найдено.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    supplier = equip.supplier
    user = User.query.get(session['user_id'])

    if not _can_edit_supplier(user, supplier.id):
        flash('Нет прав.', 'danger')
        return redirect(url_for('suppliers.view_subcontractor', supplier_id=supplier.id))

    db.session.delete(equip)
    db.session.commit()

    flash('Оборудование удалено.', 'info')
    return redirect(url_for('suppliers.view_subcontractor', supplier_id=supplier.id))


# ============================================================
#  ФАЙЛЫ СУБПОДРЯДЧИКОВ
# ============================================================

@bp.route('/subcontractor/<int:supplier_id>/file/upload', methods=['POST'])
@login_required
def upload_subcontractor_file(supplier_id):
    """Загрузить файл к субподрядчику."""
    user = User.query.get(session['user_id'])
    supplier = Supplier.query.get_or_404(supplier_id)

    if not supplier.is_subcontractor:
        flash('Файлы можно загружать только для субподрядчиков.', 'warning')
        return redirect(url_for('suppliers.subcontractors_list'))

    if not _can_edit_supplier(user, supplier_id):
        flash('Нет прав.', 'danger')
        return redirect(url_for('suppliers.view_subcontractor', supplier_id=supplier_id))

    file = request.files.get('file')
    if not file or not file.filename:
        flash('Выберите файл.', 'warning')
        return redirect(url_for('suppliers.view_subcontractor', supplier_id=supplier_id))

    # Получаем категорию и описание
    category = request.form.get('category', 'general')
    description = (request.form.get('description') or '').strip()
    equipment_id = request.form.get('equipment_id', type=int)

    # Сохраняем файл
    from werkzeug.utils import secure_filename
    ext = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else 'bin'
    safe_name = secure_filename(file.filename) or 'file'
    stored_name = f'{uuid.uuid4().hex}_{safe_name}.{ext}' if '.' not in safe_name else f'{uuid.uuid4().hex}_{safe_name}'

    # Создаём директорию для файлов субподрядчиков
    upload_folder = app.config.get('UPLOAD_FOLDER', '/var/www/workspace/uploads')
    sub_folder = os.path.join(upload_folder, 'subcontractor_files', str(supplier_id))
    os.makedirs(sub_folder, exist_ok=True)

    file_path = os.path.join(sub_folder, stored_name)
    file.save(file_path)

    # Получаем размер и тип файла
    file_size = os.path.getsize(file_path)
    file_type = file.content_type or 'application/octet-stream'

    subcontractor_file = SubcontractorFile(
        supplier_id=supplier_id,
        equipment_id=equipment_id,
        original_name=file.filename,
        stored_name=os.path.join('subcontractor_files', str(supplier_id), stored_name),
        file_size=file_size,
        file_type=file_type,
        category=category,
        description=description,
        uploaded_by=user.id,
    )
    db.session.add(subcontractor_file)
    db.session.commit()

    flash('Файл загружен!', 'success')
    return redirect(url_for('suppliers.view_subcontractor', supplier_id=supplier_id))


@bp.route('/subcontractor-file/<int:file_id>/download')
@login_required
def download_subcontractor_file(file_id):
    """Скачать файл субподрядчика."""
    f = db.session.get(SubcontractorFile, file_id)
    if not f:
        flash('Файл не найден.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    supplier = f.supplier
    user = User.query.get(session['user_id'])

    if not _can_view_supplier(user, supplier.id):
        flash('Нет доступа.', 'danger')
        return redirect(url_for('suppliers.suppliers_list'))

    file_path = os.path.join(
        app.config.get('UPLOAD_FOLDER', '/var/www/workspace/uploads'),
        f.stored_name,
    )

    if os.path.exists(file_path):
        return send_file(
            file_path,
            as_attachment=True,
            download_name=f.original_name,
        )
    else:
        flash('Файл не найден на сервере.', 'danger')
        return redirect(url_for('suppliers.view_subcontractor', supplier_id=supplier.id))


@bp.route('/subcontractor-file/<int:file_id>/delete', methods=['POST'])
@login_required
def delete_subcontractor_file(file_id):
    """Удалить файл субподрядчика."""
    f = db.session.get(SubcontractorFile, file_id)
    if not f:
        flash('Файл не найден.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    supplier = f.supplier
    user = User.query.get(session['user_id'])

    if not _can_edit_supplier(user, supplier.id):
        flash('Нет прав.', 'danger')
        return redirect(url_for('suppliers.view_subcontractor', supplier_id=supplier.id))

    # Удаляем физический файл
    file_path = os.path.join(
        app.config.get('UPLOAD_FOLDER', '/var/www/workspace/uploads'),
        f.stored_name,
    )
    if os.path.exists(file_path):
        try:
            os.remove(file_path)
        except OSError:
            pass

    db.session.delete(f)
    db.session.commit()

    flash('Файл удалён.', 'info')
    return redirect(url_for('suppliers.view_subcontractor', supplier_id=supplier.id))