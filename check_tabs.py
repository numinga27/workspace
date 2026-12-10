"""Check if all tab panes are inside the main tab-content."""
with open('/var/www/workspace/templates/project.html') as f:
    lines = f.readlines()

# Find main tab-content
main_tc = None
for i, line in enumerate(lines):
    if 'class="tab-content"' in line and 'id="adminAssignTaskForm"' not in ''.join(lines[i-5:i]):
        # Check if this is the main one (not nested)
        if i > 490 and i < 500:
            main_tc = i
            break

print(f"Main tab-content at line {main_tc + 1}")

# Find all tab panes
tab_panes = []
for i, line in enumerate(lines):
    if 'tab-pane' in line and 'role="tabpanel"' in line:
        tab_panes.append((i + 1, line.strip()))

print(f"\nTab panes found: {len(tab_panes)}")
for ln, txt in tab_panes:
    print(f"  Line {ln}: {txt[:80]}")

# Check if all tab panes are after main tab-content and before its closing
# Count divs to find where main tab-content closes
balance = 0
main_tc_close = None
for i in range(main_tc, len(lines)):
    line = lines[i]
    open_count = line.count('<div')
    close_count = line.count('</div>')
    balance += open_count - close_count
    
    # Check if we're closing the main tab-content
    # The main tab-content is the 3rd div (row > col-md-8 > tab-content)
    # So when balance goes from 3 to 2, we've closed tab-content
    if balance == 2 and close_count > 0 and i > main_tc + 100:
        main_tc_close = i
        break

print(f"\nMain tab-content closes at line {main_tc_close + 1 if main_tc_close else 'NOT FOUND'}")

# Check if all tab panes are between main_tc and main_tc_close
all_inside = True
for ln, txt in tab_panes:
    if ln < main_tc or (main_tc_close and ln > main_tc_close):
        print(f"  WARNING: Tab pane at line {ln} is OUTSIDE tab-content!")
        all_inside = False

if all_inside:
    print("\nAll tab panes are INSIDE tab-content ✓")
else:
    print("\nSome tab panes are OUTSIDE tab-content ✗")

# Check div balance at main_tc_close
print(f"\nDiv balance at line {main_tc_close + 1}: {balance}")
