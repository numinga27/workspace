"""Check div balance from line 632 to 760."""
with open('/var/www/workspace/templates/project.html') as f:
    lines = f.readlines()

balance = 0
for i in range(631, 760):
    line = lines[i]
    open_count = line.count('<div')
    close_count = line.count('</div>')
    balance += open_count - close_count
    
    if i >= 630 and i <= 640:
        print(f"Line {i+1}: balance={balance} | {line.rstrip()[:80]}")
    elif i >= 745 and i <= 760:
        print(f"Line {i+1}: balance={balance} | {line.rstrip()[:80]}")

print(f"\nFinal balance at line 758: {balance}")
print("If balance > 0, there are unclosed divs inside the collapsible section")
