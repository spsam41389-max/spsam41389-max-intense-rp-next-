import os

input_file = "IntenseRP_Next_v2_Documentation.md"
docs_dir = "docs"

with open(input_file, "r", encoding="utf-8") as f:
    content = f.read()

# The first couple of lines are the main title, skip those or just start looking for <!-- SOURCE: 
parts = content.split("<!-- SOURCE: ")
for part in parts:
    if not part.strip() or part.startswith("# IntenseRP Next v2 - Complete Documentation"):
        continue
    
    # Extract filename
    first_line_end = part.find("-->")
    if first_line_end == -1:
        continue
        
    file_path = part[:first_line_end].strip()
    file_content = part[first_line_end+3:].lstrip()
    
    full_path = os.path.join(docs_dir, file_path)
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    
    with open(full_path, "w", encoding="utf-8") as f:
        f.write(file_content)
        
print("Successfully split the documentation!")
