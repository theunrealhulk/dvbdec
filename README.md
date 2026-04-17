# DVB Decompiler

A Python tool to analyze and extract VBA source code from AutoCAD DVB (VBA Project) files.

## Overview

DVB files are AutoCAD VBA Project files stored in OLE Compound Document format. The VBA code inside is compressed using the MS-OVBA compression algorithm. This script parses the OLE structure and decompresses the VBA content, allowing you to view and extract the source code.

## Features

- List all modules, classes, and forms in a DVB file
- Extract the VBA source code of any specific module, class, or form
- Decode MS-OVBA compressed VBA code
- Works with AutoCAD VBA Project files (.dvb)

## Requirements

- Python 3.7+
- [oletools](https://github.com/decalage2/oletools) - For OLE parsing and VBA extraction
- [olefile](https://github.com/decalage2/oletools) - OLE file reader (included with oletools)

## Installation

1. Install Python 3.7 or later from [python.org](https://www.python.org/downloads/)

2. Install the required dependencies:

```bash
pip install oletools
```

That's it! The oletools package includes both `olefile` and the VBA parser.

## Usage

### Command Line

#### List all items in a DVB file

```bash
python readDvb.py "path/to/file.dvb"
```

Output:
```
======================================================================
              AutoCAD DVB VBA Project Analyzer
======================================================================

File: path/to/file.dvb
Size: 323072 bytes
Project Name: BlockLibrary

=== Standard Modules ===
  ThisDrawing
  Utility

=== Class Modules ===
  ColorBtnHandler
  Component_Item
  Component_Group
  ImgHandler

=== Forms ===
  Main_frm
  frmCreateItem
  Insersion_frm

======================================================================
Total: 9 items
======================================================================
```

#### List only modules

```bash
python readDvb.py "path/to/file.dvb" --modules
```

#### List only classes

```bash
python readDvb.py "path/to/file.dvb" --classes
```

#### List only forms

```bash
python readDvb.py "path/to/file.dvb" --forms
```

#### Extract a specific module, class, or form

```bash
python readDvb.py "path/to/file.dvb" -i "Utility"
```

This outputs the full VBA source code for the "Utility" module.

### Python API

#### Import the module

```python
from readDvb import read_dvb_item
```

#### Extract VBA content

```python
content = read_dvb_item("path/to/file.dvb", "ModuleName")
print(content)
```

#### Analyze the DVB file

```python
from readDvb import analyze_dvb

info = analyze_dvb("path/to/file.dvb")
print(f"Project Name: {info['project_name']}")
print(f"Modules: {info['module_names']}")
print(f"Classes: {info['class_names']}")
print(f"Forms: {info['form_names']}")
```

#### List specific item types

```python
from readDvb import list_modules, list_classes, list_forms

modules = list_modules("path/to/file.dvb")
classes = list_classes("path/to/file.dvb")
forms = list_forms("path/to/file.dvb")
```

## How It Works

1. **OLE Parsing**: The DVB file is an OLE Compound Document (same format as older Office files). The script uses `olefile` and `oletools` to parse the OLE structure.

2. **VBA Stream Detection**: VBA code is stored in special streams within the OLE file structure (typically under `VBA` folder).

3. **MS-OVBA Decompression**: VBA source code is compressed using Microsoft's VBA compression algorithm. The `ms-ovba-compression` algorithm is used to decompress the code.

4. **Extraction**: The decompressed code is then cleaned and returned as readable VBA source.

## Examples

### Extract all modules to separate files

```python
import os
from readDvb import list_modules, read_dvb_item

dvb_file = "myproject.dvb"
output_dir = "extracted"

if not os.path.exists(output_dir):
    os.makedirs(output_dir)

for module in list_modules(dvb_file):
    content = read_dvb_item(dvb_file, module)
    filename = os.path.join(output_dir, f"{module}.bas")
    with open(filename, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Extracted: {filename}")
```

### Search for a specific function

```python
from readDvb import list_modules, read_dvb_item

dvb_file = "myproject.dvb"
search_term = "InsertBlock"

for module in list_modules(dvb_file):
    content = read_dvb_item(dvb_file, module)
    if search_term in content:
        print(f"Found '{search_term}' in module: {module}")
```

## Troubleshooting

### "No VBA content found"

Some DVB files may use different compression formats. If extraction returns garbled text or nothing, the file may need a different decompression approach.

### "Module not found"

Make sure you're using the exact name as listed by the script. Module names are case-sensitive.

### Permission errors

Make sure you have read permissions for the DVB file and write permissions for the output directory.

## License

This script is provided as-is for extracting VBA code from your own DVB files. Make sure you have the right to decompile files you own or have permission to analyze.

## See Also

- [oletools](https://github.com/decalage2/oletools) - The underlying tools used for OLE parsing
- [MS-OVBA specification](https://github.com/Beakerboy/MS-OVBA-Compression) - Documentation on the compression algorithm