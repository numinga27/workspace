"""Add notes tab to project.html without breaking existing tabs."""
import re

with open('/Users/andrejkrylov/Desktop/fist/work_space_kvk/templates/project.html') as f:
    content = f.read()

# 1. Add notes tab link after chat tab
notes_tab = '''    <li class="nav-item">
        <a class="nav-link" id="notes-tab" data-bs-toggle="tab" href="#notes" role="tab">
            <i class="bi bi-sticky"></i> {{ _('Заметки') }} <span class="badge bg-secondary" id="projectNotesBadge">0</span>
        </a>
    </li>
'''
content = content.replace(
    '    <li class="nav-item">\n        <a class="nav-link" id="chat-tab"',
    notes_tab + '    <li class="nav-item">\n        <a class="nav-link" id="chat-tab"'
)

# 2. Add notes tab pane before chat tab-pane
notes_pane = '''            <!-- ЗАМЕТКИ -->
            <div class="tab-pane fade" id="notes" role="tabpanel">
                <div class="card">
                    <div class="card-header py-2 d-flex justify-content-between align-items-center">
                        <span><i class="bi bi-sticky"></i> Заметки проекта</span>
                        {% if can_manage %}
                        <button type="button" class="btn btn-primary btn-sm"
                                data-bs-toggle="collapse" data-bs-target="#addProjectNoteForm">
                            <i class="bi bi-plus-lg"></i> Добавить
                        </button>
                        {% endif %}
                    </div>
                    {% if can_manage %}
                    <div class="collapse" id="addProjectNoteForm">
                        <div class="card-body">
                            <form id="addProjectNoteFormEl">
                                <div class="mb-2">
                                    <input type="text" id="newProjectNoteTitle" class="form-control form-control-sm"
                                           placeholder="Заголовок">
                                </div>
                                <div class="mb-2">
                                    <textarea id="newProjectNoteBody" class="form-control" rows="3"
                                              placeholder="Текст заметки..."></textarea>
                                </div>
                                <button type="button" class="btn btn-sm btn-primary" onclick="addProjectNote()">
                                    <i class="bi bi-check-circle"></i> Сохранить заметку
                                </button>
                            </form>
                        </div>
                    </div>
                    {% endif %}
                    <div class="card-body p-0">
                        <div id="projectNotesList" class="text-center text-muted py-3">
                            <i class="bi bi-hourglass-split" style="font-size: 24px; opacity: 0.3;"></i>
                            <p class="small mb-0">Загрузка...</p>
                        </div>
                    </div>
                </div>
            </div>

'''
content = content.replace(
    '            <!-- ЧАТ -->\n            <div class="tab-pane fade" id="chat" role="tabpanel">',
    notes_pane + '            <!-- ЧАТ -->\n            <div class="tab-pane fade" id="chat" role="tabpanel">'
)

# 3. Add notes JS before </script>
notes_js = '''
// ─── Project Notes ──────────────────────────────────────────────
var currentProjectId = {{ project.id }};

async function loadProjectNotes() {
    try {
        var res = await fetch('/api/notes?project_id=' + currentProjectId + '&only_project_notes=1');
        if (!res.ok) return;
        var notes = await res.json();
        renderProjectNotes(notes);
    } catch(e) { console.error(e); }
}

function renderProjectNotes(notes) {
    var container = document.getElementById('projectNotesList');
    var badge = document.getElementById('projectNotesBadge');
    if (badge) badge.textContent = notes.length;

    if (!notes.length) {
        container.innerHTML = '<div class="text-center text-muted py-4">' +
            '<i class="bi bi-sticky" style="font-size: 32px; opacity: 0.3; display: block; margin-bottom: 8px;"></i>' +
            '<p class="small mb-0">Заметок пока нет</p>' +
            '<p class="small text-muted">Создайте первую заметку для команды</p></div>';
        return;
    }

    var html = '';
    for (var i = 0; i < notes.length; i++) {
        var n = notes[i];
        var authorHtml = '';
        if (n.author && n.author.first_name) {
            authorHtml = '<div class="small text-muted mb-1">✏️ ' + n.author.first_name + ' ' + (n.author.last_name || '') + ' · ' + n.updated_at + '</div>';
        }
        html += '<div class="p-3 border-bottom">' +
            '<div class="fw-bold small mb-1">' + (n.title || 'Без заголовка') + '</div>' +
            '<div class="small mb-1" style="white-space:pre-wrap;">' + (n.body || '') + '</div>' +
            authorHtml +
        '</div>';
    }
    container.innerHTML = html;
}

async function addProjectNote() {
    var title = document.getElementById('newProjectNoteTitle').value.trim();
    var body = document.getElementById('newProjectNoteBody').value.trim();

    if (!title && !body) { alert('Введите заголовок или текст'); return; }

    try {
        var res = await fetch('/api/notes', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                title: title || 'Заметка',
                body: body,
                type: 'project',
                project_id: currentProjectId
            })
        });
        if (!res.ok) { alert('Ошибка: ' + res.status); return; }
        document.getElementById('newProjectNoteTitle').value = '';
        document.getElementById('newProjectNoteBody').value = '';
        var collapseEl = document.getElementById('addProjectNoteForm');
        if (collapseEl) {
            var bsCollapse = bootstrap.Collapse.getInstance(collapseEl);
            if (bsCollapse) bsCollapse.hide();
        }
        loadProjectNotes();
    } catch(e) { alert('Ошибка: ' + e.message); }
}

// Загружаем заметки при загрузке страницы
loadProjectNotes();
'''

# Insert before </script>
content = content.replace('</script>', notes_js + '</script>')

with open('/Users/andrejkrylov/Desktop/fist/work_space_kvk/templates/project.html', 'w') as f:
    f.write(content)

print("project.html updated")

# Verify structure
with open('/Users/andrejkrylov/Desktop/fist/work_space_kvk/templates/project.html') as f:
    lines = f.readlines()

open_divs = sum(1 for line in lines if '<div' in line)
close_divs = sum(1 for line in lines if '</div>' in line)
print(f"Div balance: {open_divs} open, {close_divs} close")

# Check tab panes
tab_panes = [i+1 for i, line in enumerate(lines) if 'tab-pane' in line and 'role="tabpanel"' in line]
print(f"Tab panes at lines: {tab_panes}")

# Check notes tab
notes_tab_found = any('id="notes-tab"' in line for line in lines)
notes_pane_found = any('id="notes"' in line and 'tab-pane' in line for line in lines)
print(f"Notes tab found: {notes_tab_found}, Notes pane found: {notes_pane_found}")
