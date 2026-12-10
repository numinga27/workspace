"""Check div balance from line 495 to 760."""
with open('/var/www/workspace/templates/project.html') as f:
    lines = f.readlines()

balance = 0
for i in range(494, 760):
    line = lines[i]
    open_count = line.count('<div')
    close_count = line.count('</div>')
    balance += open_count - close_count
    
    if i >= 750 and i <= 760:
        print(f"Line {i+1}: balance={balance} | {line.rstrip()[:80]}")

print(f"\nFinal balance at line 758: {balance}")
print("Expected: 3 (row, col-md-8, tab-content all still open)")
