"""Find exactly what closes tab-content at line 758."""
with open('/var/www/workspace/templates/project.html') as f:
    lines = f.readlines()

# Count divs from line 495 (0-indexed: 494) to find what closes tab-content
balance = 0
tab_content_depth = 3  # row > col-md-8 > tab-content
current_depth = 0

for i in range(494, 760):
    line = lines[i]
    open_count = line.count('<div')
    close_count = line.count('</div>')
    balance += open_count - close_count
    
    if i >= 753 and i <= 760:
        print(f"Line {i+1}: balance={balance} open={open_count} close={close_count} | {line.rstrip()[:100]}")

print(f"\nFinal balance at line 758: {balance}")
print("Expected: 3 (row, col-md-8, tab-content all still open)")
print("If balance < 3, tab-content was closed prematurely")
