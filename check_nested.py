"""Check div balance from line 632 to 860."""
with open('/var/www/workspace/templates/project.html') as f:
    lines = f.readlines()

# Check div balance from line 632 (nested tab-content) to line 860
balance = 0
for i in range(631, 865):
    line = lines[i]
    open_count = line.count('<div')
    close_count = line.count('</div>')
    balance += open_count - close_count
    
    if i >= 855 and i <= 865:
        print(f"Line {i+1}: balance={balance} open={open_count} close={close_count} | {line.rstrip()[:80]}")

print(f"\nFinal balance at line 860: {balance}")
print("If balance > 0, there are unclosed divs")
print("If balance == 0, all divs are properly closed")
