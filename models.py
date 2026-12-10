from datetime import datetime, timezone
from extensions import db
from datetime import datetime
from extensions import db


def _utcnow():
    """Возвращает текущее UTC-время как naive datetime.

    Naive — потому что в БД поля DateTime хранят naive значения,
    и сравнение aware vs naive даёт TypeError.
    """
    return datetime.utcnow()


# ============================================================
#  СВЯЗКА ПРОЕКТ ↔ СУБПОДРЯДЧИК (many-to-many)
# ============================================================

project_subcontractor = db.Table(
    'project_subcontractor',
    db.Column('project_id', db.Integer, db.ForeignKey('project.id', ondelete='CASCADE'), primary_key=True),
    db.Column('supplier_id', db.Integer, db.ForeignKey('supplier.id', ondelete='CASCADE'), primary_key=True),
    db.Column('added_at', db.DateTime, default=_utcnow),
)


# ============================================================
#  ПОЛЬЗОВАТЕЛЬ
# ============================================================

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    company = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)

    # ← Роли:
    #   'user'       — обычный пользователь
    #   'supervisor' — супервизор (полный паритет с админом)
    #   'admin'      — главный администратор
    role = db.Column(db.String(20), default='user')

    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=_utcnow)

    # ← НОВОЕ: разрешение видеть всех заказчиков и поставщиков
    can_view_all_contacts = db.Column(db.Boolean, default=False)

    # ← Дополнительные поля для админки
    last_login_at = db.Column(db.DateTime, nullable=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)

    def set_password(self, raw_password):
        from werkzeug.security import generate_password_hash
        self.password = generate_password_hash(raw_password, method='pbkdf2:sha256')

    def check_password(self, raw_password):
        from werkzeug.security import check_password_hash
        if self.password.startswith(('pbkdf2:', 'scrypt:', 'argon2')):
            return check_password_hash(self.password, raw_password)
        return self.password == raw_password

    # ---- Хелперы для ролей ----

    @property
    def is_admin(self):
        """Главный администратор."""
        return self.role == 'admin'

    @property
    def is_supervisor(self):
        """Супервизор (полный паритет с админом)."""
        return self.role == 'supervisor'

    @property
    def is_privileged(self):
        """Админ ИЛИ супервизор — видят всё, могут всё.
        Используется ВМЕСТО `user.role == 'admin'` во всём коде."""
        return self.role in ('admin', 'supervisor')

    @property
    def role_display(self):
        """Человеческое название роли."""
        return {
            'admin': 'Администратор',
            'supervisor': 'Супервизор',
            'user': 'Пользователь',
        }.get(self.role, self.role)

    @property
    def full_name(self):
        return f'{self.first_name} {self.last_name}'

    @property
    def can_view_contacts(self):
        """Может ли пользователь видеть все заказчики и поставщики.
        
        Приоритет:
        - admin / supervisor — всегда да;
        - явный флаг can_view_all_contacts — да;
        - иначе — нет (логика «гость/не гость» решается в utils.py).
        """
        if self.is_privileged:
            return True
        return bool(self.can_view_all_contacts)

    # ---- Relationships ----
    projects = db.relationship('ProjectMember', back_populates='user', lazy=True)
    created_projects = db.relationship(
        'Project', backref='creator', lazy=True, foreign_keys='Project.created_by'
    )
    assigned_tasks = db.relationship(
        'Task', backref='assignee', lazy='selectin', foreign_keys='Task.assigned_to'
    )
    created_tasks = db.relationship(
        'Task', backref='task_creator', lazy='selectin', foreign_keys='Task.created_by'
    )
    supervisor_tasks = db.relationship(
        'Task', backref='supervisor', lazy='selectin', foreign_keys='Task.supervisor_id'
    )
    messages = db.relationship('Message', backref='author', lazy='selectin')
    uploaded_files = db.relationship('File', backref='uploader', lazy='selectin')
    invitations_sent = db.relationship(
        'Invitation', backref='inviter', lazy=True, foreign_keys='Invitation.invited_by'
    )
    created_milestones = db.relationship(
        'Milestone', backref='milestone_creator', lazy=True, foreign_keys='Milestone.created_by'
    )
    todos_assigned = db.relationship(
        'Todo', backref='todo_assignee', lazy='selectin', foreign_keys='Todo.assigned_to'
    )
    todos_created = db.relationship(
        'Todo', backref='todo_creator', lazy='selectin', foreign_keys='Todo.created_by'
    )
    reports = db.relationship('Report', backref='report_author', lazy='selectin')
    contact_profile = db.relationship(
        'ContactPerson', backref='user', uselist=False,
        foreign_keys='ContactPerson.user_id'
    )
    task_reads = db.relationship('TaskRead', backref='user', lazy=True)
    todo_reads = db.relationship('TodoRead', backref='user', lazy=True)

    # Кто создал этого пользователя (для аудита)
    created_by = db.relationship(
        'User', remote_side=[id], backref='created_users',
        foreign_keys=[created_by_id]
    )


# ============================================================
#  ЗАКАЗЧИК
# ============================================================

class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    inn = db.Column(db.String(20), nullable=True)
    contact_person = db.Column(db.String(100), nullable=True)
    phone = db.Column(db.String(50), nullable=True)
    email = db.Column(db.String(100), nullable=True)
    address = db.Column(db.String(300), nullable=True)
    created_at = db.Column(db.DateTime, default=_utcnow)

    projects = db.relationship('Project', backref='customer', lazy=True)
    contacts = db.relationship(
        'ContactPerson', backref='customer', lazy=True,
        cascade='all, delete-orphan',
        foreign_keys='ContactPerson.customer_id'
    )


# ============================================================
#  ПОСТАВЩИК / СУБПОДРЯДЧИК
# ============================================================

class Supplier(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    inn = db.Column(db.String(20), nullable=True)
    contact_person = db.Column(db.String(100), nullable=True)
    phone = db.Column(db.String(50), nullable=True)
    email = db.Column(db.String(100), nullable=True)
    address = db.Column(db.String(300), nullable=True)
    supplier_type = db.Column(db.String(20), default='supplier')
    created_at = db.Column(db.DateTime, default=_utcnow)

    # ---- Legacy (используется старым subcontractor_id) ----
    projects = db.relationship(
        'Project', backref='supplier', lazy=True,
        foreign_keys='Project.supplier_id'
    )
    subcontractor_projects = db.relationship(
        'Project', backref='subcontractor', lazy=True,
        foreign_keys='Project.subcontractor_id'
    )

    # ---- NEW: many-to-many субподрядчиков ----
    # Обратная связь `subcontracted_projects` создаётся через backref
    # в Project.subcontractors.

    contacts = db.relationship(
        'ContactPerson', backref='supplier', lazy=True,
        cascade='all, delete-orphan',
        foreign_keys='ContactPerson.supplier_id'
    )

    @property
    def is_subcontractor(self):
        return self.supplier_type == 'subcontractor'

    @property
    def type_display(self):
        return 'Субподрядчик' if self.is_subcontractor else 'Группа компаний АМ Станко'


# ============================================================
#  КОНТАКТНОЕ ЛИЦО
# ============================================================

class ContactPerson(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(150), nullable=False)
    position = db.Column(db.String(100), nullable=True)
    phone = db.Column(db.String(50), nullable=True)
    email = db.Column(db.String(100), nullable=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customer.id'), nullable=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey('supplier.id'), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=_utcnow)

    __table_args__ = (
        db.CheckConstraint(
            '(customer_id IS NOT NULL AND supplier_id IS NULL) OR '
            '(customer_id IS NULL AND supplier_id IS NOT NULL)',
            name='contact_belongs_to_one'
        ),
    )

    @property
    def belongs_to(self):
        if self.customer:
            return self.customer
        return self.supplier

    @property
    def belongs_to_type(self):
        return 'customer' if self.customer_id else 'supplier'


# ============================================================
#  ФИЛИАЛ КОМПАНИИ (Company)
# ============================================================

class Company(db.Model):
    """Филиал/подразделение компании, которое ведёт проекты.

    Раньше филиал хранился просто строкой в Project.company_name.
    Теперь это отдельная сущность со справочником.
    """
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False, unique=True, index=True)
    inn = db.Column(db.String(20), nullable=True)
    address = db.Column(db.String(300), nullable=True)
    phone = db.Column(db.String(50), nullable=True)
    email = db.Column(db.String(100), nullable=True)
    color = db.Column(db.String(20), default='#6366f1')
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=_utcnow)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)

    creator = db.relationship('User', foreign_keys=[created_by_id])

    @property
    def projects_count(self):
        return Project.query.filter_by(company_id=self.id).count()

    @property
    def color_hex(self):
        return self.color or '#6366f1'

    def __repr__(self):
        return f'<Company {self.id}: {self.name}>'


# ============================================================
#  ПРОЕКТ
# ============================================================

class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=_utcnow)
    is_active = db.Column(db.Boolean, default=True)

    # Филиал компании
    company_id = db.Column(db.Integer, db.ForeignKey('company.id'), nullable=True, index=True)
    # Legacy-поля: раньше хранили филиал как строку. Оставляем для обратной совместимости,
    # синхронизируются с Company при сохранении проекта.
    company_name = db.Column(db.String(200), nullable=True, index=True)
    company_color = db.Column(db.String(20), default='#6366f1')

    # Связи с внешними компаниями
    customer_id = db.Column(db.Integer, db.ForeignKey('customer.id'), nullable=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey('supplier.id'), nullable=True)

    # ← LEGACY: старое поле "один субподрядчик". Оставлено для совместимости.
    subcontractor_id = db.Column(db.Integer, db.ForeignKey('supplier.id'), nullable=True)

    start_date = db.Column(db.DateTime, nullable=True)
    end_date = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.String(20), default='active')

    # ---- Хелперы ----
    @property
    def company_display(self):
        """Название филиала: сначала из связи Company, потом — legacy строка."""
        if self.company_ref:
            return self.company_ref.name
        return self.company_name or 'Без филиала'

    @property
    def has_company(self):
        return bool(self.company_id or self.company_name)

    @property
    def completion_percentage(self):
        """Прогресс = доля завершённых вех + доля задач текущей вехи, нормированная на вес вехи.

        Пример: 4 вехи, 1 завершена = 25% от вех.
        В текущей вехе 4 задачи, 1 завершена = 25% от 25% = 6.25%.
        Итого: 25% + 6.25% = 31%.
        """
        milestones = Milestone.query.filter_by(project_id=self.id)\
            .order_by(Milestone.order_index).all()

        if milestones:
            total_m = len(milestones)
            completed_m = sum(1 for m in milestones if m.is_completed)

            # Доля завершённых вех
            progress = (completed_m / total_m) * 100

            # Если есть незавершённая веха — добавляем прогресс задач текущей вехи
            if completed_m < total_m:
                current = None
                for m in milestones:
                    if not m.is_completed:
                        current = m
                        break
                if current:
                    tasks = Task.query.filter_by(
                        milestone_id=current.id, parent_task_id=None
                    ).all()
                    if tasks:
                        done = sum(1 for t in tasks if t.status == 'completed')
                        # Нормировка: доля задач * вес одной вехи
                        progress += (done / len(tasks)) * (100 / total_m)

            return min(100, int(progress))

        # Fallback: нет вех — считаем по задачам
        tasks = Task.query.filter_by(project_id=self.id, parent_task_id=None).all()
        if not tasks:
            return 0
        completed = sum(1 for t in tasks if t.status == 'completed')
        return int(completed / len(tasks) * 100)

    @property
    def current_milestone(self):
        milestones = Milestone.query.filter_by(project_id=self.id)\
            .order_by(Milestone.order_index).all()
        for m in milestones:
            if not m.is_completed:
                return m
        return milestones[-1] if milestones else None

    @property
    def is_overdue(self):
        if self.status == 'completed' or not self.end_date:
            return False
        return self.end_date < _utcnow()

    @property
    def days_overdue(self):
        if not self.is_overdue:
            return 0
        return (_utcnow() - self.end_date).days

    # ---- Relationships ----
    company_ref = db.relationship('Company', backref='projects', lazy=True,
                                  foreign_keys=[company_id])

    subcontractors = db.relationship(
        'Supplier',
        secondary=project_subcontractor,
        backref=db.backref('subcontracted_projects', lazy='dynamic'),
        lazy='selectin',
    )

    members = db.relationship(
        'ProjectMember', back_populates='project', lazy=True,
        cascade='all, delete-orphan'
    )
    tasks = db.relationship(
        'Task', backref='project', lazy=True,
        cascade='all, delete-orphan'
    )
    messages = db.relationship(
        'Message', backref='project', lazy=True,
        cascade='all, delete-orphan'
    )
    folders = db.relationship(
        'Folder', backref='project', lazy=True,
        cascade='all, delete-orphan'
    )
    files = db.relationship(
        'File', backref='project', lazy=True,
        cascade='all, delete-orphan'
    )
    invitations = db.relationship(
        'Invitation', backref='project', lazy=True,
        cascade='all, delete-orphan'
    )
    milestones = db.relationship(
        'Milestone', backref='project', lazy=True,
        order_by='Milestone.order_index',
        cascade='all, delete-orphan'
    )
    reports = db.relationship(
        'Report', backref='project', lazy=True,
        cascade='all, delete-orphan'
    )
    todos = db.relationship(
        'Todo', backref='project', lazy=True,
        cascade='all, delete-orphan'
    )
    events = db.relationship(
        'Event', backref='project', lazy=True,
        cascade='all, delete-orphan'
    )
    message_reads = db.relationship(
        'MessageRead', backref='project', lazy=True,
        cascade='all, delete-orphan'
    )


# ============================================================
#  ВЕХА
# ============================================================

class Milestone(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    order_index = db.Column(db.Integer, default=0)
    is_completed = db.Column(db.Boolean, default=False)
    completed_at = db.Column(db.DateTime, nullable=True)
    due_date = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=_utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    @property
    def is_overdue(self):
        if self.is_completed or not self.due_date:
            return False
        return self.due_date < _utcnow()

    @property
    def days_overdue(self):
        if not self.is_overdue:
            return 0
        return (_utcnow() - self.due_date).days

    @property
    def days_left(self):
        if self.is_completed or not self.due_date:
            return None
        delta = self.due_date - _utcnow()
        return delta.days if delta.days >= 0 else 0

    @property
    def progress_percentage(self):
        """Прогресс вехи: доля завершённых задач верхнего уровня.
        Если веха is_completed — 100%. Если задач нет — 0%."""
        if self.is_completed:
            return 100
        tasks = Task.query.filter_by(
            milestone_id=self.id, parent_task_id=None
        ).all()
        if not tasks:
            return 0
        done = sum(1 for t in tasks if t.status == 'completed')
        return int(done / len(tasks) * 100)

    @property
    def tasks_total(self):
        return Task.query.filter_by(
            milestone_id=self.id, parent_task_id=None
        ).count()

    @property
    def tasks_done(self):
        return Task.query.filter_by(
            milestone_id=self.id, parent_task_id=None, status='completed'
        ).count()


# ============================================================
#  УЧАСТНИК ПРОЕКТА
# ============================================================

class ProjectMember(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    role_in_project = db.Column(db.String(30), default='member')
    joined_at = db.Column(db.DateTime, default=_utcnow)
    is_guest = db.Column(db.Boolean, default=False)

    user = db.relationship('User', back_populates='projects')
    project = db.relationship('Project', back_populates='members')

    ROLE_NAMES = {
        # Своя команда
        'admin':          'Руководитель проекта',
        'manager':        'Менеджер',
        'chief_engineer': 'Главный инженер',
        'logistic':       'Логистик',
        'member':         'Участник',

        # Группа компаний АМ Станко
        'am_stanko_admin':    'АМ Станко · Руководитель',
        'am_stanko_manager':  'АМ Станко · Менеджер',
        'am_stanko_engineer': 'АМ Станко · Гл. инженер',
        'am_stanko_logistic': 'АМ Станко · Логистик',
        'am_stanko_member':   'АМ Станко · Участник',

        # Служебное
        'guest': 'Гость',
    }

    OWN_TEAM_ROLES = ['admin', 'manager', 'chief_engineer', 'logistic', 'member']

    AM_STANKO_ROLES = [
        'am_stanko_admin',
        'am_stanko_manager',
        'am_stanko_engineer',
        'am_stanko_logistic',
        'am_stanko_member',
    ]

    MANAGE_ROLES = [
        'admin', 'manager',
        'am_stanko_admin', 'am_stanko_manager',
    ]

    SELECTABLE_ROLES = [
        ('admin',          'Руководитель проекта'),
        ('manager',        'Менеджер'),
        ('chief_engineer', 'Главный инженер'),
        ('logistic',       'Логистик'),
        ('member',         'Участник'),
        ('am_stanko_admin',    'АМ Станко · Руководитель'),
        ('am_stanko_manager',  'АМ Станко · Менеджер'),
        ('am_stanko_engineer', 'АМ Станко · Гл. инженер'),
        ('am_stanko_logistic', 'АМ Станко · Логистик'),
        ('am_stanko_member',   'АМ Станко · Участник'),
    ]

    @property
    def role_display(self):
        if self.is_guest:
            return 'Гость'
        return self.ROLE_NAMES.get(self.role_in_project, self.role_in_project)

    @property
    def is_am_stanko(self):
        return self.role_in_project in self.AM_STANKO_ROLES

    @property
    def is_own_team(self):
        return not self.is_guest and self.role_in_project in self.OWN_TEAM_ROLES

    @property
    def is_manager(self):
        return self.role_in_project in self.MANAGE_ROLES


# ============================================================
#  ЗАДАЧА
# ============================================================

class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), default='new')
    start_date = db.Column(db.DateTime, default=_utcnow)
    due_date = db.Column(db.DateTime, nullable=True)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    assigned_to = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=_utcnow)

    parent_task_id = db.Column(db.Integer, db.ForeignKey('task.id'), nullable=True)
    parent_task = db.relationship('Task', remote_side=[id], backref='subtasks')

    milestone_id = db.Column(db.Integer, db.ForeignKey('milestone.id'), nullable=True)
    comment = db.Column(db.Text, nullable=True)

    # ← Постановщик задачи:
    #   'normal'      — обычная задача (создана в проекте)
    #   'admin'       — поставлена администратором
    #   'supervisor'  — поставлена супервизором
    source = db.Column(db.String(20), default='normal', index=True)
    supervisor_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    supervisor_comment = db.Column(db.Text, nullable=True)

    files = db.relationship('File', backref='task', lazy=True)
    milestone = db.relationship('Milestone', backref='tasks')
    read_marks = db.relationship('TaskRead', backref='task', lazy=True,
                                 cascade='all, delete-orphan')

    @property
    def is_overdue(self):
        if self.status == 'completed' or not self.due_date:
            return False
        return self.due_date < _utcnow()

    @property
    def days_overdue(self):
        if not self.is_overdue:
            return 0
        return (_utcnow() - self.due_date).days

    @property
    def is_from_admin(self):
        return self.source == 'admin'

    @property
    def is_from_supervisor(self):
        return self.source == 'supervisor'

    @property
    def is_from_privileged(self):
        return self.source in ('admin', 'supervisor')

    @property
    def poster(self):
        """Кто поставил задачу: супервизор/админ или создатель."""
        if self.supervisor:
            return self.supervisor
        return self.task_creator


# ============================================================
#  TO-DO
# ============================================================

class Todo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(300), nullable=False)
    is_done = db.Column(db.Boolean, default=False)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    assigned_to = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=_utcnow)
    done_at = db.Column(db.DateTime, nullable=True)

    due_date = db.Column(db.DateTime, nullable=True)
    comment = db.Column(db.Text, nullable=True)

    read_marks = db.relationship('TodoRead', backref='todo', lazy=True,
                                 cascade='all, delete-orphan')

    @property
    def is_overdue(self):
        if self.is_done or not self.due_date:
            return False
        return self.due_date < _utcnow()

    @property
    def days_overdue(self):
        if not self.is_overdue:
            return 0
        return (_utcnow() - self.due_date).days

    @property
    def status_key(self):
        if self.is_done:
            return 'done'
        if self.is_overdue:
            return 'overdue'
        return 'new'


# ============================================================
#  СОБЫТИЕ
# ============================================================

class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=True)
    all_day = db.Column(db.Boolean, default=False)
    color = db.Column(db.String(20), default='blue')

    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=True)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=_utcnow)

    event_type = db.Column(db.String(20), default='project')
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)

    creator = db.relationship('User', foreign_keys=[created_by], backref='events_created')
    owner = db.relationship('User', foreign_keys=[owner_id], backref='personal_events')

    COLOR_MAP = {
        'blue':   '#5b5bd6',
        'green':  '#16a34a',
        'red':    '#dc2626',
        'orange': '#f59e0b',
        'purple': '#8b5cf6',
        'teal':   '#0891b2',
    }

    @property
    def color_hex(self):
        return self.COLOR_MAP.get(self.color, '#5b5bd6')

    @property
    def is_personal(self):
        return self.event_type == 'personal'


# ============================================================
#  ОТЧЁТ
# ============================================================

class Report(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=True)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    milestone_id = db.Column(db.Integer, db.ForeignKey('milestone.id'), nullable=True)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=_utcnow)

    reason = db.Column(db.String(50), default='on_track')
    reason_detail = db.Column(db.Text, nullable=True)
    delay_days = db.Column(db.Integer, default=0)

    milestone = db.relationship('Milestone')

    REASON_NAMES = {
        'on_track': ('Всё по плану', 'success'),
        'delay_supply': ('Задержка поставки', 'warning'),
        'scope_change': ('Изменение ТЗ', 'info'),
        'contractor': ('Проблема с подрядчиком', 'warning'),
        'force_majeure': ('Форс-мажор', 'danger'),
        'budget': ('Проблемы с бюджетом', 'danger'),
        'other': ('Другое', 'secondary'),
    }

    @property
    def reason_display(self):
        return self.REASON_NAMES.get(self.reason, ('—', 'secondary'))

    @property
    def reason_color(self):
        return self.REASON_NAMES.get(self.reason, ('—', 'secondary'))[1]


# ============================================================
#  СООБЩЕНИЕ
# ============================================================

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=_utcnow)
    updated_at = db.Column(db.DateTime, nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)

    # ← НОВОЕ: цитата (reply)
    reply_to_id = db.Column(
        db.Integer, db.ForeignKey('message.id', ondelete='SET NULL'),
        nullable=True, index=True,
    )
    reply_to = db.relationship('Message', remote_side=[id], backref='replies')

    # ← НОВОЕ: вложения
    attachments = db.relationship(
        'File', backref='message', lazy='selectin',
        cascade='all, delete-orphan', foreign_keys='File.message_id',
    )


class MessageRead(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    last_read_at = db.Column(db.DateTime, default=_utcnow)

    __table_args__ = (
        db.UniqueConstraint('user_id', 'project_id', name='unique_user_project_read'),
    )

    user = db.relationship('User', backref='message_reads')


# ============================================================
#  ОТМЕТКА ПРОЧТЕНИЯ ОТДЕЛЬНЫХ СООБЩЕНИЙ (галочки)
# ============================================================

class MessageReadReceipt(db.Model):
    """Кто прочитал конкретное сообщение."""
    id = db.Column(db.Integer, primary_key=True)
    message_id = db.Column(
        db.Integer, db.ForeignKey('message.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    read_at = db.Column(db.DateTime, default=_utcnow)

    __table_args__ = (
        db.UniqueConstraint('message_id', 'user_id', name='unique_msg_user_read'),
    )

    message = db.relationship('Message', backref='read_receipts')
    user = db.relationship('User')


# ============================================================
#  УПОМИНАНИЯ В ЧАТЕ (@Иван Иванов)
# ============================================================

class MessageMention(db.Model):
    """Упоминание пользователя в сообщении чата через @."""
    id = db.Column(db.Integer, primary_key=True)
    message_id = db.Column(
        db.Integer,
        db.ForeignKey('message.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )
    project_id = db.Column(
        db.Integer,
        db.ForeignKey('project.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )
    created_at = db.Column(db.DateTime, default=_utcnow)
    is_read = db.Column(db.Boolean, default=False, index=True)

    message = db.relationship(
        'Message',
        backref=db.backref('mentions', lazy=True, cascade='all, delete-orphan')
    )
    user = db.relationship('User', backref='mentions')
    project = db.relationship('Project', backref='mentions')

    __table_args__ = (
        db.UniqueConstraint('message_id', 'user_id', name='unique_message_mention'),
    )

    def __repr__(self):
        return f'<MessageMention msg={self.message_id} user={self.user_id} read={self.is_read}>'


# ============================================================
#  УВЕДОМЛЕНИЯ О ЗАДАЧАХ
# ============================================================

class TaskRead(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    task_id = db.Column(db.Integer, db.ForeignKey('task.id'), nullable=False)
    read_at = db.Column(db.DateTime, default=_utcnow)

    __table_args__ = (
        db.UniqueConstraint('user_id', 'task_id', name='unique_user_task_read'),
    )


class TodoRead(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    todo_id = db.Column(db.Integer, db.ForeignKey('todo.id'), nullable=False)
    read_at = db.Column(db.DateTime, default=_utcnow)

    __table_args__ = (
        db.UniqueConstraint('user_id', 'todo_id', name='unique_user_todo_read'),
    )


# ============================================================
#  ПАПКИ И ФАЙЛЫ
# ============================================================

class Folder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    parent_folder_id = db.Column(db.Integer, db.ForeignKey('folder.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=_utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    parent = db.relationship('Folder', remote_side=[id], backref='subfolders')
    files = db.relationship('File', backref='folder', lazy=True)


class File(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    original_name = db.Column(db.String(255), nullable=False)
    stored_name = db.Column(db.String(255), nullable=False)
    file_size = db.Column(db.Integer, default=0)
    file_type = db.Column(db.String(100), nullable=True)
    # project_id теперь nullable (для вложений поддержки вне проекта)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=True)
    folder_id = db.Column(db.Integer, db.ForeignKey('folder.id'), nullable=True)
    task_id = db.Column(db.Integer, db.ForeignKey('task.id'), nullable=True)
    uploaded_at = db.Column(db.DateTime, default=_utcnow)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    is_private = db.Column(db.Boolean, default=False, index=True)

    # ← НОВОЕ: вложения сообщений
    message_id = db.Column(
        db.Integer,
        db.ForeignKey('message.id', ondelete='CASCADE'),
        nullable=True, index=True,
    )
    support_message_id = db.Column(
        db.Integer,
        db.ForeignKey('support_message.id', ondelete='CASCADE'),
        nullable=True, index=True,
    )

    access_list = db.relationship(
        'FileAccess',
        backref='file',
        lazy=True,
        cascade='all, delete-orphan',
    )

    def is_visible_to(self, user):
        """Может ли пользователь видеть файл.

        Видят:
          - все, если файл не приватный;
          - загрузивший;
          - admin / supervisor;
          - те, кто в FileAccess.

        ВАЖНО: если self.project_id is None (вложение поддержки),
        обычная логика проекта не применяется — вызывающий код
        должен использовать services.attachments.can_view_attachment.
        """
        if not self.is_private:
            return True
        if not user:
            return False
        if user.id == self.uploaded_by:
            return True
        if getattr(user, 'is_privileged', False):
            return True
        return any(a.user_id == user.id for a in self.access_list)


class FileAccess(db.Model):
    """Кому разрешён доступ к приватному файлу.

    Если File.is_private = False — таблица не используется.
    Если True — видят только:
      - uploaded_by
      - admin / supervisor
      - те, кто в FileAccess
    """
    __tablename__ = 'file_access'

    id = db.Column(db.Integer, primary_key=True)
    file_id = db.Column(
        db.Integer,
        db.ForeignKey('file.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    granted_at = db.Column(db.DateTime, default=_utcnow)

    user = db.relationship('User', backref='file_accesses')

    __table_args__ = (
        db.UniqueConstraint('file_id', 'user_id', name='unique_file_user_access'),
    )

    def __repr__(self):
        return f'<FileAccess file={self.file_id} user={self.user_id}>'


# ============================================================
#  УВЕДОМЛЕНИЯ (внутри системы)
# ============================================================

class Notification(db.Model):
    """Уведомления пользователя — задачи, события, чат, админ."""
    __tablename__ = 'notification'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    # Тип: 'task', 'event', 'chat', 'admin', 'mention'
    type = db.Column(db.String(30), nullable=False, default='chat')
    title = db.Column(db.String(255), nullable=False)
    body = db.Column(db.Text, nullable=True)
    # Ссылка куда перейти
    url = db.Column(db.String(500), nullable=True)
    # Связь с сущностью
    related_type = db.Column(db.String(50), nullable=True)  # 'task', 'message', 'event'
    related_id = db.Column(db.Integer, nullable=True)
    # Проект (если применимо)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=True)
    # От кого
    from_user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)

    is_read = db.Column(db.Boolean, default=False, index=True)
    created_at = db.Column(db.DateTime, default=_utcnow, index=True)

    user = db.relationship('User', backref='notifications', foreign_keys=[user_id])
    project = db.relationship('Project', backref='notifications')
    from_user = db.relationship('User', foreign_keys=[from_user_id])

    def __repr__(self):
        return f'<Notification #{self.id} user={self.user_id} type={self.type} read={self.is_read}>'


# ============================================================
#  ПРИГЛАШЕНИЕ
# ============================================================

class Invitation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(100), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    invited_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    role = db.Column(db.String(30), default='member')
    token = db.Column(db.String(64), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=_utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    is_used = db.Column(db.Boolean, default=False)


# ============================================================
#  PUSH-ПОДПИСКА (Web Push / PWA)
# ============================================================

class PushSubscription(db.Model):
    """Подписка пользователя на web-push уведомления.

    Один пользователь может иметь несколько подписок (несколько устройств).
    """
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    endpoint = db.Column(db.Text, nullable=False, unique=True)
    p256dh = db.Column(db.Text, nullable=False)
    auth = db.Column(db.Text, nullable=False)
    user_agent = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=_utcnow)
    last_used_at = db.Column(db.DateTime, nullable=True)
    is_active = db.Column(db.Boolean, default=True, index=True)

    user = db.relationship('User', backref='push_subscriptions')

    def __repr__(self):
        return f'<PushSubscription user={self.user_id} active={self.is_active}>'   


# ============================================================
#  ТЕХПОДДЕРЖКА
# ============================================================

class SupportTicket(db.Model):
    """Обращение в техподдержку.

    Один пользователь — много тикетов. Тикет — набор сообщений.
    Статус:
      - 'open'    — открыт (есть непрочитанные со стороны админа или юзера)
      - 'closed'  — закрыт (админ закрыл)
    """
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    subject = db.Column(db.String(200), nullable=False, default='Обращение в поддержку')
    status = db.Column(db.String(20), default='open', index=True)
    created_at = db.Column(db.DateTime, default=_utcnow)
    updated_at = db.Column(db.DateTime, default=_utcnow, onupdate=_utcnow)

    # Счётчики непрочитанных
    unread_for_user = db.Column(db.Integer, default=0)   # сколько юзер не прочитал ответов
    unread_for_admin = db.Column(db.Integer, default=0)  # сколько админ не прочитал от юзера

    # Отношения
    user = db.relationship('User', backref='support_tickets',
                           foreign_keys=[user_id])
    messages = db.relationship(
        'SupportMessage',
        backref='ticket',
        lazy='dynamic',
        cascade='all, delete-orphan',
        order_by='SupportMessage.created_at',
    )

    @property
    def last_message(self):
        return self.messages.order_by(SupportMessage.created_at.desc()).first()

    @property
    def is_closed(self):
        return self.status == 'closed'

    @property
    def display_subject(self):
        """Короткая тема для отображения — по первому сообщению."""
        first = self.messages.order_by(SupportMessage.created_at.asc()).first()
        if first:
            text = first.text.strip().split('\n')[0]
            return text[:80] + ('…' if len(text) > 80 else '')
        return self.subject or 'Обращение в поддержку'


class SupportMessage(db.Model):
    """Сообщение внутри тикета поддержки."""
    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(
        db.Integer,
        db.ForeignKey('support_ticket.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    author_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
    )
    # 'user' — обычный пользователь, 'admin' — админ/супервизор
    role = db.Column(db.String(20), default='user', index=True)
    text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=_utcnow, index=True)
    updated_at = db.Column(db.DateTime, nullable=True)
    is_read = db.Column(db.Boolean, default=False)

    # ← НОВОЕ: цитата (reply)
    reply_to_id = db.Column(
        db.Integer, db.ForeignKey('support_message.id', ondelete='SET NULL'),
        nullable=True, index=True,
    )
    reply_to = db.relationship('SupportMessage', remote_side=[id], backref='replies')

    # ← НОВОЕ: вложения
    attachments = db.relationship(
        'File', backref='support_message', lazy='selectin',
        cascade='all, delete-orphan', foreign_keys='File.support_message_id',
    )

    author = db.relationship('User', foreign_keys=[author_id])     

# ============================================================
#  ЖУРНАЛ ДЕЙСТВИЙ
# ============================================================

class ActivityLog(db.Model):
    """Журнал действий пользователей.

    Логируются: login, logout, create_*, edit_*, delete_*.
    НЕ логируются: обычные просмотры страниц, действия админа.
    Хранение — 30 дней (очистка через cron).
    """
    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='SET NULL'),
        nullable=True,
        index=True,
    )
    user_name = db.Column(db.String(120), nullable=True)  # снапшот имени
    user_role = db.Column(db.String(20), nullable=True)

    # Действие: 'login', 'logout', 'create_project', 'delete_task', ...
    action = db.Column(db.String(50), nullable=False, index=True)

    # Объект: 'project', 'task', 'customer', 'supplier', ...
    target_type = db.Column(db.String(30), nullable=True, index=True)
    target_id = db.Column(db.Integer, nullable=True)
    target_name = db.Column(db.String(200), nullable=True)

    # Дополнительное описание
    details = db.Column(db.Text, nullable=True)

    ip_address = db.Column(db.String(45), nullable=True)
    user_agent = db.Column(db.String(255), nullable=True)

    created_at = db.Column(db.DateTime, default=_utcnow, index=True)

    user = db.relationship('User', backref='activity_logs', foreign_keys=[user_id])

    # Действия, которые логируем
    ACTIONS_DISPLAY = {
        'login': 'Вход в систему',
        'logout': 'Выход из системы',
        'create_project': 'Создание проекта',
        'edit_project': 'Редактирование проекта',
        'delete_project': 'Удаление проекта',
        'create_task': 'Создание задачи',
        'edit_task': 'Редактирование задачи',
        'delete_task': 'Удаление задачи',
        'create_todo': 'Создание To-Do',
        'edit_todo': 'Редактирование To-Do',
        'delete_todo': 'Удаление To-Do',
        'create_milestone': 'Создание вехи',
        'edit_milestone': 'Редактирование вехи',
        'delete_milestone': 'Удаление вехи',
        'create_customer': 'Создание заказчика',
        'edit_customer': 'Редактирование заказчика',
        'delete_customer': 'Удаление заказчика',
        'create_supplier': 'Создание поставщика',
        'edit_supplier': 'Редактирование поставщика',
        'delete_supplier': 'Удаление поставщика',
        'create_subcontractor': 'Создание субподрядчика',
        'edit_subcontractor': 'Редактирование субподрядчика',
        'delete_subcontractor': 'Удаление субподрядчика',
        'create_company': 'Создание филиала',
        'edit_company': 'Редактирование филиала',
        'delete_company': 'Удаление филиала',
        'create_user': 'Создание пользователя',
        'edit_user': 'Редактирование пользователя',
        'delete_user': 'Удаление пользователя',
        'set_role': 'Смена роли пользователя',
        'toggle_user_active': 'Блокировка/разблокировка',
    }

    @property
    def action_display(self):
        return self.ACTIONS_DISPLAY.get(self.action, self.action)

    @property
    def user_display(self):
        """Имя пользователя — из связи или из снапшота."""
        if self.user:
            return self.user.full_name
        return self.user_name or 'Неизвестный'

    @property
    def target_display(self):
        """Отображение объекта действия."""
        if not self.target_type:
            return ''
        type_names = {
            'project': 'Проект',
            'task': 'Задача',
            'todo': 'To-Do',
            'milestone': 'Веха',
            'customer': 'Заказчик',
            'supplier': 'Поставщик',
            'subcontractor': 'Субподрядчик',
            'company': 'Филиал',
            'user': 'Пользователь',
        }
        label = type_names.get(self.target_type, self.target_type)
        if self.target_name:
            return f'{label}: {self.target_name}'
        if self.target_id:
            return f'{label} #{self.target_id}'
        return label

    @property
    def icon(self):
        """Иконка по типу действия."""
        if self.action.startswith('create_'):
            return 'plus-circle-fill'
        if self.action.startswith('edit_'):
            return 'pencil-fill'
        if self.action.startswith('delete_'):
            return 'trash-fill'
        if self.action == 'login':
            return 'box-arrow-in-right'
        if self.action == 'logout':
            return 'box-arrow-right'
        if self.action == 'set_role':
            return 'shield-fill'
        if self.action == 'toggle_user_active':
            return 'lock-fill'
        return 'activity'

    @property
    def color(self):
        """Цвет иконки по типу действия."""
        if self.action.startswith('create_'):
            return 'success'
        if self.action.startswith('edit_'):
            return 'warning'
        if self.action.startswith('delete_'):
            return 'danger'
        if self.action == 'login':
            return 'info'
        if self.action == 'logout':
            return 'secondary'
        return 'primary'    


class EventRecipient(db.Model):
    """Получатель уведомления о событии (и участник события в личном календаре)."""
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(
        db.Integer,
        db.ForeignKey('event.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    is_read = db.Column(db.Boolean, default=False, index=True)
    created_at = db.Column(db.DateTime, default=_utcnow)

    event = db.relationship(
        'Event',
        backref=db.backref('recipients', lazy=True, cascade='all, delete-orphan')
    )
    user = db.relationship('User', backref='event_recipients')

    __table_args__ = (
        db.UniqueConstraint('event_id', 'user_id', name='unique_event_recipient'),
    )

    def __repr__(self):
        return f'<EventRecipient event={self.event_id} user={self.user_id}>'


# ============================================================
#  ВИДЕОКОНФЕРЕНЦИИ
# ============================================================
class ConferenceInvite(db.Model):
    """Приглашения на видеоконференцию."""
    __tablename__ = 'conference_invite'

    id = db.Column(db.Integer, primary_key=True)
    from_user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    to_user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    room_id = db.Column(db.String(50), nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default='pending')
    # 'pending', 'accepted', 'expired', 'cancelled'
    created_at = db.Column(db.DateTime, default=_utcnow, index=True)

    from_user = db.relationship('User', foreign_keys=[from_user_id])
    to_user = db.relationship('User', foreign_keys=[to_user_id])

    __table_args__ = (
        db.UniqueConstraint('room_id', 'to_user_id', name='unique_room_user'),
    )

    def __repr__(self):
        return f'<ConferenceInvite {self.id} room={self.room_id} from={self.from_user_id} to={self.to_user_id}>'


# ============================================================
#  ЗАМЕТКИ — личные и проектные
# ============================================================

class Note(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(300), default='')
    body = db.Column(db.Text, default='')
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id', ondelete='CASCADE'), nullable=True)
    # Связь с задачей (заметка к завершённой задаче)
    task_id = db.Column(db.Integer, db.ForeignKey('task.id', ondelete='SET NULL'), nullable=True)
    # Если project_id NULL — заметка личная
    # Если task_id NOT NULL — заметка привязана к задаче
    is_private = db.Column(db.Boolean, default=False, index=True)
    # is_private=True → заметка видна только автору (даже в проекте)
    # is_private=False → заметка видна всем участникам проекта
    created_at = db.Column(db.DateTime, default=_utcnow)
    updated_at = db.Column(db.DateTime, default=_utcnow, onupdate=_utcnow)

    __table_args__ = (
        db.Index('idx_note_user', 'user_id'),
        db.Index('idx_note_project', 'project_id'),
        db.Index('idx_note_task', 'task_id'),
        db.Index('idx_note_private', 'user_id', 'is_private'),
    )

    author = db.relationship('User')
    task = db.relationship('Task', backref='notes', lazy=True)
    attachments = db.relationship('NoteAttachment', backref='note', lazy='dynamic',
                                  cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Note {self.id} title={self.title[:30]}>'


class NoteAttachment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    note_id = db.Column(db.Integer, db.ForeignKey('note.id', ondelete='CASCADE'), nullable=False)
    original_name = db.Column(db.String(255), nullable=False)
    stored_name = db.Column(db.String(255), nullable=False)
    file_size = db.Column(db.Integer)
    file_type = db.Column(db.String(100))
    uploaded_by = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'))

    uploader = db.relationship('User')

    def __repr__(self):
        return f'<NoteAttachment {self.id} note={self.note_id}>'


# ============================================================
#  ОБОРУДОВАНИЕ СУБПОДРЯДЧИКОВ
# ============================================================

class SubcontractorEquipment(db.Model):
    """Оборудование субподрядчика (фрезерные, токарные станки и т.д.)."""
    __tablename__ = 'subcontractor_equipment'

    id = db.Column(db.Integer, primary_key=True)
    supplier_id = db.Column(
        db.Integer, db.ForeignKey('supplier.id', ondelete='CASCADE'),
        nullable=False, index=True
    )
    name = db.Column(db.String(200), nullable=False)
    # 'milling' — фрезерный, 'turning' — токарный, 'grinding' — шлифовальный,
    # 'laser' — лазерный, 'cnc' — ЧПУ, 'other' — другое
    equipment_type = db.Column(db.String(30), default='other')
    description = db.Column(db.Text, nullable=True)
    specifications = db.Column(db.Text, nullable=True)
    # Технические характеристики в формате "ключ: значение"
    category = db.Column(db.String(50), default='general')
    uploaded_at = db.Column(db.DateTime, default=_utcnow)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)

    uploader = db.relationship('User', foreign_keys=[uploaded_by])
    supplier = db.relationship('Supplier', backref='equipment', lazy=True)

    TYPE_NAMES = {
        'milling': 'Фрезерный',
        'turning': 'Токарный',
        'grinding': 'Шлифовальный',
        'laser': 'Лазерный',
        'cnc': 'ЧПУ',
        'other': 'Другое',
    }

    def __repr__(self):
        return f'<SubcontractorEquipment {self.id} {self.name}>'


# ============================================================
#  ФАЙЛЫ СУБПОДРЯДЧИКОВ
# ============================================================

class SubcontractorFile(db.Model):
    """Файлы субподрядчика (предложения, ТЗ, спецификации)."""
    __tablename__ = 'subcontractor_file'

    id = db.Column(db.Integer, primary_key=True)
    supplier_id = db.Column(
        db.Integer, db.ForeignKey('supplier.id', ondelete='CASCADE'),
        nullable=False, index=True
    )
    equipment_id = db.Column(
        db.Integer, db.ForeignKey('subcontractor_equipment.id', ondelete='CASCADE'),
        nullable=True, index=True
    )
    original_name = db.Column(db.String(255), nullable=False)
    stored_name = db.Column(db.String(255), nullable=False)
    file_size = db.Column(db.Integer, default=0)
    file_type = db.Column(db.String(100), nullable=True)
    category = db.Column(db.String(50), default='general')
    # 'general' — общий, 'proposal' — предложение, 'tech_spec' — тех. характеристики
    description = db.Column(db.Text, nullable=True)
    uploaded_at = db.Column(db.DateTime, default=_utcnow)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)

    uploader = db.relationship('User', foreign_keys=[uploaded_by])
    supplier = db.relationship('Supplier', backref='files', lazy=True)
    equipment = db.relationship('SubcontractorEquipment', backref='files', lazy=True)

    CATEGORY_NAMES = {
        'general': 'Общий',
        'proposal': 'Предложение',
        'tech_spec': 'Технические характеристики',
    }

    def __repr__(self):
        return f'<SubcontractorFile {self.id} supplier={self.supplier_id}>'