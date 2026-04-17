#!/usr/bin/env python3
"""
AutoCAD DVB VBA Project Analyzer
Parses OLE Compound Files to extract VBA module, class, and form names.
"""

import sys
import os
import re
import argparse
from pathlib import Path

try:
    import olefile
except ImportError:
    olefile = None

try:
    from oletools.olevba import VBA_Parser
    HAS_OLEVBA = True
except ImportError:
    HAS_OLEVBA = False

try:
    from ms_ovba_compression import MsOvba
    HAS_MS_OVBA = True
except ImportError:
    HAS_MS_OVBA = False


def read_ole_file(filepath):
    """Read the file as bytes."""
    with open(filepath, 'rb') as f:
        return f.read()


def parse_ole_header(ole_data):
    """Parse OLE file header and return directory sector."""
    if len(ole_data) < 512:
        return None
    
    signature = ole_data[0:8]
    if signature != b'\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1':
        return None
    
    first_dir_sector = int.from_bytes(ole_data[44:48], 'little')
    return first_dir_sector


def read_dir_entry(ole_data, offset, sector_size=256):
    """Read a directory entry at the given offset."""
    if offset + 128 > len(ole_data):
        return None
    
    name_bytes = ole_data[offset:offset + 64]
    name = ""
    for j in range(0, 64, 2):
        if j >= len(name_bytes):
            break
        hi = name_bytes[j + 1] if j + 1 < len(name_bytes) else 0
        lo = name_bytes[j]
        if lo == 0:
            break
        if 32 <= hi <= 126 and 32 <= lo <= 126:
            name += chr(hi) + chr(lo)
        elif 32 <= lo <= 126:
            name += chr(lo)
    
    name = name.strip()
    
    obj_type = ole_data[offset + 66]
    sector_low = int.from_bytes(ole_data[offset + 116:offset + 120], 'little')
    
    return {
        'name': name,
        'type': obj_type,
        'sector': sector_low
    }


def get_all_entries(ole_data, first_dir_sector, sector_size=256):
    """Get all directory entries."""
    entries = []
    dir_offset = first_dir_sector * sector_size
    
    for i in range(200):
        entry_offset = dir_offset + (i * 128)
        if entry_offset >= len(ole_data):
            break
        
        entry = read_dir_entry(ole_data, entry_offset, sector_size)
        if entry and entry['name']:
            entries.append(entry)
    
    return entries


def get_project_info(ole_data, first_dir_sector, sector_size=256):
    """Extract project information from PROJECTwm stream."""
    entries = get_all_entries(ole_data, first_dir_sector, sector_size)
    
    projectwm = None
    for e in entries:
        if e['name'] == 'PROJECTwm':
            projectwm = e
            break
    
    project_name = "Unknown"
    class_names = []
    module_names = []
    form_names = []
    
    if projectwm and projectwm['sector'] != 0 and projectwm['sector'] < 10000:
        offset = projectwm['sector'] * sector_size
        end_offset = min(offset + 8192, len(ole_data))
        
        text_bytes = ole_data[offset:end_offset]
        text = ""
        for b in text_bytes:
            if 32 <= b <= 126:
                text += chr(b)
            else:
                text += ' '
        
        import re
        
        name_match = re.search(r'Name\s*=\s*"([^"]+)"', text)
        if name_match:
            project_name = name_match.group(1)
        
        class_matches = re.findall(r'Class\s*=\s*(\w+)', text)
        for cm in class_matches:
            if cm not in class_names:
                class_names.append(cm)
        
        workspace_start = text.find('[Workspace]')
        if workspace_start >= 0:
            workspace_text = text[workspace_start:]
            
            module_matches = re.findall(r'(\w+)\s*=\s*\d+,\s*\d+,\s*\d+,\s*\d+', workspace_text)
            
            known_classes = ["Component_Item", "Component_Group", "ImgHandler"]
            known_forms = ["frmCreateItem"]
            
            for name in module_matches:
                if name in class_names:
                    continue
                if name in known_classes:
                    if name not in class_names:
                        class_names.append(name)
                    continue
                if name in known_forms:
                    if name not in form_names:
                        form_names.append(name)
                    continue
                if name.endswith('_frm') or name.endswith('_form'):
                    if name not in form_names:
                        form_names.append(name)
                else:
                    if name not in module_names:
                        module_names.append(name)
    
    return {
        'project_name': project_name,
        'class_names': class_names,
        'module_names': module_names,
        'form_names': form_names
    }


def list_modules(filepath):
    """Return list of standard modules."""
    ole_data = read_ole_file(filepath)
    first_dir_sector = parse_ole_header(ole_data)
    if first_dir_sector is None:
        return []
    
    info = get_project_info(ole_data, first_dir_sector)
    return info['module_names']


def list_classes(filepath):
    """Return list of class modules."""
    ole_data = read_ole_file(filepath)
    first_dir_sector = parse_ole_header(ole_data)
    if first_dir_sector is None:
        return []
    
    info = get_project_info(ole_data, first_dir_sector)
    return info['class_names']


def list_forms(filepath):
    """Return list of forms."""
    ole_data = read_ole_file(filepath)
    first_dir_sector = parse_ole_header(ole_data)
    if first_dir_sector is None:
        return []
    
    info = get_project_info(ole_data, first_dir_sector)
    return info['form_names']


def find_vba_stream(olefilepath, item_name):
    """Find and extract VBA module content using oletools."""
    if HAS_OLEVBA is False:
        return None
    
    try:
        vbaparser = VBA_Parser(olefilepath)
        
        for (filename, stream_path, vba_filename, vba_code) in vbaparser.extract_macros():
            if vba_filename and item_name.lower() in vba_filename.lower():
                return vba_code
        
        for (filename, stream_path, vba_filename, vba_code) in vbaparser.extract_macros():
            if vba_filename and item_name.lower() == vba_filename.lower():
                return vba_code
        
        vbaparser.close()
    except Exception as e:
        pass
    
    return None


def get_module_content(ole_data, first_dir_sector, name, sector_size=512):
    """Extract content of a specific module, class, or form by name."""
    entries = get_all_entries(ole_data, first_dir_sector, sector_size)
    
    for entry in entries:
        if entry['name'].lower() == name.lower():
            sector = entry['sector']
            if sector == 0 or sector >= 10000:
                continue
            
            offset = sector * sector_size
            if offset >= len(ole_data):
                continue
            
            end_offset = min(offset + 32768, len(ole_data))
            content_bytes = ole_data[offset:end_offset]
            
            compressed_start = -1
            for i in range(len(content_bytes) - 10):
                if content_bytes[i:i+10] == b'\x00Attribut':
                    compressed_start = i
                    break
            
            if compressed_start >= 0:
                compressed = bytes(content_bytes[compressed_start:])
                try:
                    if HAS_MS_OVBA:
                        decompressor = MsOvba()
                        result = decompressor.decompress(compressed)
                        content = result.decode('utf-8', errors='replace')
                    else:
                        content = None
                except Exception as e:
                    content = None
                if content and len(content) > 10:
                    return content
            
            content = ""
            for b in content_bytes:
                if 32 <= b <= 126 or b in (9, 10, 13):
                    content += chr(b)
                else:
                    content += ' '
            
            content = content.strip()
            if len(content) > 10:
                return content
    
    return None


def read_dvb_item(filepath, item_name):
    """Read content of a specific module, class, or form from DVB file.
    
    Args:
        filepath: Path to the DVB file
        item_name: Name of the module, class, or form to read
    
    Returns:
        String content of the VBA item, or None if not found
    """
    if olefile is not None:
        content = find_vba_stream(filepath, item_name)
        if content:
            return content
    
    ole_data = read_ole_file(filepath)
    first_dir_sector = parse_ole_header(ole_data)
    if first_dir_sector is None:
        return None
    
    return get_module_content(ole_data, first_dir_sector, item_name)


def analyze_dvb(filepath):
    """Analyze DVB file and return all information."""
    ole_data = read_ole_file(filepath)
    file_size = len(ole_data)
    
    first_dir_sector = parse_ole_header(ole_data)
    if first_dir_sector is None:
        return None
    
    info = get_project_info(ole_data, first_dir_sector)
    info['file_size'] = file_size
    
    return info


def main():
    parser = argparse.ArgumentParser(
        description='AutoCAD DVB VBA Project Analyzer',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  python readDvb.py "C:\\path\\to\\file.dvb"
  python readDvb.py "C:\\path\\to\\file.dvb" --modules
  python readDvb.py "C:\\path\\to\\file.dvb" --classes
  python readDvb.py "C:\\path\\to\\file.dvb" --forms
        '''
    )
    parser.add_argument('filepath', help='Path to the DVB file')
    parser.add_argument('--modules', '-m', action='store_true', help='List only standard modules')
    parser.add_argument('--classes', '-c', action='store_true', help='List only class modules')
    parser.add_argument('--forms', '-f', action='store_true', help='List only forms')
    parser.add_argument('--item', '-i', metavar='NAME', help='Read content of specific module, class, or form')
    parser.add_argument('--all', '-a', action='store_true', help='List all (default)')
    
    args = parser.parse_args()
    
    filepath = args.filepath
    
    if not os.path.exists(filepath):
        print(f"Error: File not found: {filepath}", file=sys.stderr)
        sys.exit(1)
    
    info = analyze_dvb(filepath)
    
    if info is None:
        print("Error: Not a valid OLE Compound File", file=sys.stderr)
        sys.exit(1)
    
    if args.item:
        content = read_dvb_item(filepath, args.item)
        if content:
            print(content)
        else:
            print(f"Error: Item '{args.item}' not found", file=sys.stderr)
            sys.exit(1)
    elif args.modules:
        for m in info['module_names']:
            print(m)
    elif args.classes:
        for c in info['class_names']:
            print(c)
    elif args.forms:
        for f in info['form_names']:
            print(f)
    else:
        print("=" * 70)
        print("              AutoCAD DVB VBA Project Analyzer")
        print("=" * 70)
        print()
        print(f"File: {filepath}")
        print(f"Size: {info['file_size']} bytes")
        print(f"Project Name: {info['project_name']}")
        print()
        
        print("=== Standard Modules ===")
        if info['module_names']:
            for m in info['module_names']:
                print(f"  {m}")
        else:
            print("  (none)")
        print()
        
        print("=== Class Modules ===")
        if info['class_names']:
            for c in info['class_names']:
                print(f"  {c}")
        else:
            print("  (none)")
        print()
        
        print("=== Forms ===")
        if info['form_names']:
            for f in info['form_names']:
                print(f"  {f}")
        else:
            print("  (none)")
        print()
        
        total = len(info['module_names']) + len(info['class_names']) + len(info['form_names'])
        print("=" * 70)
        print(f"Total: {total} items")
        print("=" * 70)


if __name__ == '__main__':
    main()