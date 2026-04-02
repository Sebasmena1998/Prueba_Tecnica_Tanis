import pandas as pd
import os
import re
from pathlib import Path

def parse_las_file(filepath):
    """
    Parsea un archivo LAS de forma optimizada usando regex
    """
    
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Extraer CURVE INFORMATION
    curve_match = re.search(r'~CURVE INFORMATION\s*\n(.*?)\n~OTHER', content, re.DOTALL)
    if not curve_match:
        print(f"  Error: No se encontró CURVE INFORMATION")
        return None
    
    field_names = []
    for line in curve_match.group(1).split('\n'):
        if line.startswith('#'):
            continue
        match = re.match(r'^([A-Z0-9]+\s*)\s*\.([^\s:]*)\s*', line)
        if match:
            field_name = match.group(1).strip()
            field_unit = match.group(2).strip()
            field_names.append(f"{field_name}.{field_unit}" if field_unit else field_name)
    
    print(f"  Campos encontrados: {len(field_names)}")
    
    # Extraer ASCII LOG DATA
    ascii_match = re.search(r'~ASCII LOG DATA\s*\n(.*)', content, re.DOTALL)
    if not ascii_match:
        print(f"  Error: No se encontró ASCII LOG DATA")
        return None
    
    ascii_section = ascii_match.group(1)
    
    # Usar regex para encontrar bloques de datos
    timestamp_pattern = r'^\s*(\d+\.?\d*)\s*$'
    data_blocks = list(re.finditer(timestamp_pattern, ascii_section, re.MULTILINE))
    
    print(f"  Timestamps encontrados: {len(data_blocks)}")
    
    data_rows = []
    
    for idx, match in enumerate(data_blocks):
        timestamp = float(match.group(1))
        
        # Obtener posición del siguiente timestamp
        start_pos = match.end()
        if idx + 1 < len(data_blocks):
            end_pos = data_blocks[idx + 1].start()
        else:
            end_pos = len(ascii_section)
        
        # Extraer datos entre timestamps
        data_section = ascii_section[start_pos:end_pos]
        
        # Obtener todos los números
        row_data = [timestamp]
        numbers = re.findall(r'-?\d+\.?\d*', data_section)
        
        for num_str in numbers:
            row_data.append(float(num_str))
        
        # Completar a 44 campos + TIME.S = 45 columnas
        while len(row_data) - 1 < 44:
            row_data.append(None)
        if len(row_data) > 45:
            row_data = row_data[:45]
        
        data_rows.append(row_data)
        
        # Mostrar progreso
        if (idx + 1) % 5000 == 0:
            print(f"    Procesados: {idx + 1} registros...")
    
    if not data_rows:
        print(f"  Error: No se encontraron datos válidos")
        return None
    
    # Crear DataFrame
    column_names = ['TIME.S'] + field_names
    if len(column_names) < 45:
        column_names += [f"EXTRA_{i}" for i in range(45 - len(column_names))]
    else:
        column_names = column_names[:45]
    
    df = pd.DataFrame(data_rows, columns=column_names)
    
    print(f"  Exito: {len(df)} filas, {len(df.columns)} columnas")
    
    return df

def process_las_files(resource_path):
    """
    Procesa todos los archivos .las en la carpeta Resources
    """
    resource_folder = Path(resource_path)
    
    if not resource_folder.exists():
        print(f"La carpeta {resource_path} no existe")
        return
    
    las_files = list(resource_folder.glob('*.las'))
    
    if not las_files:
        print(f"No se encontraron archivos .las en {resource_path}")
        return
    
    for las_file in las_files:
        print(f"Procesando: {las_file.name}")
        
        df = parse_las_file(str(las_file))
        
        if df is not None:
            # Crear nombre del archivo Excel
            excel_file = las_file.parent / f"{las_file.stem}.xlsx"
            
            # Guardar a Excel
            df.to_excel(excel_file, index=False, sheet_name='Datos')
            print(f"[OK] Archivo generado: {excel_file.name}")
        else:
            print(f"[ERROR] No se pudo procesar: {las_file.name}")

if __name__ == "__main__":
    resource_path = r"c:\Users\User\Documents\Ttanis\Resources"
    process_las_files(resource_path)
    print("\n¡Proceso completado!")
