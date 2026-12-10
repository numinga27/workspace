#!/bin/bash
# Деплой всех файлов
scp /Users/andrejkrylov/Desktop/fist/work_space_kvk/blueprints/tasks.py root@136.234.79.6:/var/www/workspace/blueprints/tasks.py
scp /Users/andrejkrylov/Desktop/fist/work_space_kvk/app.py root@136.234.79.6:/var/www/workspace/app.py

# Деплой шаблона (заменить на нужный)
base64 -i /Users/andrejkrylov/Desktop/fist/work_space_kvk/templates/my_tasks.html -o /tmp/my_tasks_b64.txt && scp /tmp/my_tasks_b64.txt root@136.234.79.6:/tmp/ && ssh -i ~/.ssh/id_ed25519 -o StrictHostKeyChecking=no root@136.234.79.6 "base64 -d /tmp/my_tasks_b64.txt > /var/www/workspace/templates/my_tasks.html && echo 'HTML_OK'"

# Перезапуск
ssh -i ~/.ssh/id_ed25519 -o StrictHostKeyChecking=no root@136.234.79.6 "systemctl restart workspace.service && sleep 3 && systemctl is-active workspace.service && echo 'RESTARTED'"

# Проверка
ssh -i ~/.ssh/id_ed25519 -o StrictHostKeyChecking=no root@136.234.79.6 "grep -c 'task-card' /var/www/workspace/templates/my_tasks.html && echo 'VERIFIED'"
