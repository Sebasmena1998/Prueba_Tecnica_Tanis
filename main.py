import pandas as pd
import os
import re
from pathlib import Path

def parse_las_file(filepath):
    """
    Parsea un archivo LAS respetando la alineación de columnas
    """
    
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Extraer información del pozo (~WELL INFORMATION)
    well_info = {}
    well_match = re.search(r'~WELL INFORMATION\s*\n(.*?)\n~', content, re.DOTALL)
    if well_match:
        for line in well_match.group(1).split('\n'):
            if line.startswith('#') or not line.strip():
                continue
            # Formato: MNEM    VALUE: DESCRIPTION
            # El separador es ":" seguido de espacios
            if ':' in line:
                # Buscar el patrón ":\s+" (colon + espacios)
                parts = re.split(r':\s+', line, maxsplit=1)
                if len(parts) == 2:
                    left_part = parts[0]
                    desc = parts[1].strip()
                    
                    # Dividir left_part por múltiples espacios para separar MNEM y VALUE
                    # El MNEM termina, luego hay espacios, luego el VALUE
                    mnem_value = re.split(r'\s{2,}', left_part, maxsplit=1)
                    if len(mnem_value) == 2:
                        mnem = mnem_value[0].strip()
                        value = mnem_value[1].strip()
                        if mnem:  # Asegurarse que hay un MNEM válido
                            well_info[mnem] = {'value': value, 'description': desc}
    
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
            col_name = f"{field_name}.{field_unit}" if field_unit else field_name
            # Excluir TIME.S porque ya será la primera columna
            if col_name != 'TIME.S':
                field_names.append(col_name)
    
    print("Empezando procesamiento de datos...")
    
    # Extraer ASCII LOG DATA
    ascii_match = re.search(r'~ASCII LOG DATA\s*\n(.*)', content, re.DOTALL)
    if not ascii_match:
        print(f"  Error: No se encontró ASCII LOG DATA")
        return None
    
    ascii_section = ascii_match.group(1)
    
    # Usar regex para encontrar bloques de datos
    timestamp_pattern = r'^\s*(\d+\.?\d*)\s*$'
    data_blocks = list(re.finditer(timestamp_pattern, ascii_section, re.MULTILINE))
    
    print(f"  Numero de registros encontrados: {len(data_blocks)}")
    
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
        
        # Procesar línea por línea
        lines = data_section.split('\n')
        row_data = [timestamp]
        
        # Estructura del LAS: 6 líneas de datos
        # Definir campos esperados por línea (basado en análisis del archivo)
        fields_per_line = [8, 8, 8, 8, 8, 3]  # Total = 43 campos
        
        # Saltar la primera línea (normalmente vacía o con espacios después del timestamp)
        start_line = 1 if len(lines) > 1 and not lines[0].strip() else 0
        
        for line_idx in range(len(fields_per_line)):
            actual_line_idx = start_line + line_idx
            
            if actual_line_idx >= len(lines):
                # Si no hay más líneas, llenar con NaN
                for _ in range(fields_per_line[line_idx]):
                    row_data.append(float('nan'))
                continue
            
            line = lines[actual_line_idx]
            
            if not line.strip():
                # Si la línea está vacía, agregar NaN para todos sus campos
                for _ in range(fields_per_line[line_idx]):
                    row_data.append(float('nan'))
                continue
            
            # Dividir por espacios para obtener los valores actuales
            fields = line.split()
            
            # Agregar los valores encontrados
            for i in range(fields_per_line[line_idx]):
                if i < len(fields):
                    try:
                        row_data.append(float(fields[i]))
                    except:
                        row_data.append(float('nan'))
                else:
                    # Si faltan campos en esta línea, completar con NaN
                    row_data.append(float('nan'))
        
        # Registrar si faltaron datos
        data_count = len(row_data) - 1
        if data_count < 43 and idx < 10:
            print(f"  Aviso: Timestamp {timestamp} tiene {data_count} valores (esperados 43)")
        
        # Completar a 44 elementos (timestamp + 43 datos)
        while len(row_data) < 44:
            row_data.append(float('nan'))
        
        if len(row_data) > 44:
            row_data = row_data[:44]
        
        data_rows.append(row_data)
        
        # Mostrar progreso
        if (idx + 1) % 5000 == 0:
            print(f"    Procesados: {idx + 1} registros...")
    
    if not data_rows:
        print(f"  Error: No se encontraron datos válidos")
        return None
    
    # Crear DataFrame con datos
    column_names = ['TIME.S'] + field_names
    
    if len(column_names) != 44:
        print(f"  ERROR: Se esperaban 44 columnas, se tienen {len(column_names)}")
        return None
    
    df = pd.DataFrame(data_rows, columns=column_names)
    
    # Reemplazar valores NaN con la cadena 'NaN'
    import numpy as np
    for col in df.columns:
        df[col] = df[col].apply(lambda x: 'NaN' if pd.isna(x) else x)
    
    print(f"  Exito: {len(df)} filas, {len(df.columns)} columnas")
    print("Se esta generando el archivo Excel, esto puede tardar un momento...")
    
    return df, well_info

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
        
        result = parse_las_file(str(las_file))
        
        if result is not None:
            df, well_info = result
            # Crear nombre del archivo Excel
            excel_file = las_file.parent / f"{las_file.stem}.xlsx"
            
            # Eliminar archivo anterior si existe
            if excel_file.exists():
                try:
                    excel_file.unlink()
                except:
                    pass
            
            # Guardar a Excel con dos hojas
            with pd.ExcelWriter(excel_file, engine='xlsxwriter') as writer:
                # Primera hoja: Información del pozo (3 columnas: Campo, Valor, Descripción)
                # En el orden original del archivo LAS (sin sortear alfabéticamente)
                well_data = []
                for mnem in well_info.keys():
                    well_data.append({
                        'Campo': mnem,
                        'Valor': well_info[mnem]['value'],
                        'Descripción': well_info[mnem]['description']
                    })
                well_df = pd.DataFrame(well_data)
                well_df.to_excel(writer, sheet_name='Información del Pozo', index=False)
                
                # Segunda hoja: Datos
                df.to_excel(writer, sheet_name='Datos', index=False)
            
            print(f"[OK] Archivo generado: {excel_file.name}")
        else:
            print(f"[ERROR] No se pudo procesar: {las_file.name}")

if __name__ == "__main__":
    resource_path = r"c:\Users\User\Documents\Ttanis\Resources"
    process_las_files(resource_path)
    print("\n¡Procesamiento completado!")
