from flask import Flask, render_template, request, jsonify
import pandas as pd
import re
from datetime import datetime
import os

app = Flask(__name__)

class DPRMemberSearch:
    def __init__(self, csv_file_path):
        self.df = None
        self.load_data(csv_file_path)
    
    def load_data(self, csv_file_path):
        """Load and clean the CSV data"""
        try:
            if not os.path.exists(csv_file_path):
                print(f"File not found: {csv_file_path}")
                self.create_empty_dataframe()
                return
            
            # Read CSV with proper handling for the messy data structure
            self.df = pd.read_csv(csv_file_path, encoding='utf-8', low_memory=False)
            
            # Clean column names - remove extra whitespace
            self.df.columns = [str(col).strip() for col in self.df.columns]
            
            # Remove unnamed columns (caused by trailing commas)
            unnamed_cols = [col for col in self.df.columns if 'Unnamed' in str(col)]
            if unnamed_cols:
                self.df = self.df.drop(columns=unnamed_cols)
            
            # Remove completely empty columns
            self.df = self.df.dropna(axis=1, how='all')
            
            # Fill NaN values with empty strings
            self.df = self.df.fillna('')
            
            # Clean specific data issues based on your sample
            if 'nama' in self.df.columns:
                # Remove quotes from names
                self.df['nama'] = self.df['nama'].astype(str).str.replace('"', '').str.strip()
            
            # Process education data if it's in a long format
            if 'pendidikan' in self.df.columns:
                self.df['pendidikan_clean'] = self.df['pendidikan'].apply(self.extract_education)
            
            # Process organization data
            if 'organisasi' in self.df.columns:
                self.df['organisasi_clean'] = self.df['organisasi'].apply(self.extract_organizations)
            
            # Extract birth city from TTL
            if 'ttl' in self.df.columns and 'kotaLahir' not in self.df.columns:
                self.df['kotaLahir'] = self.df['ttl'].apply(self.extract_birth_city)
            
            # Calculate age if not present
            if 'usia' not in self.df.columns and 'ttl' in self.df.columns:
                self.df['usia'] = self.df['ttl'].apply(self.calculate_age)
            
            # Clean numeric fields
            if 'Anggota' in self.df.columns:
                self.df['Anggota'] = pd.to_numeric(self.df['Anggota'], errors='coerce')
            
            # Remove rows where Anggota ID is null (invalid data)
            self.df = self.df.dropna(subset=['Anggota'])
            
            print(f"Data loaded successfully. Shape: {self.df.shape}")
            print(f"Columns: {list(self.df.columns)}")
            
        except Exception as e:
            print(f"Error loading data: {e}")
            self.create_empty_dataframe()
    
    def create_empty_dataframe(self):
        """Create empty dataframe with expected structure"""
        columns = ['Anggota', 'link_foto', 'link_profil', 'nama', 'fraksi', 'dapil', 
                  'akd_clean', 'ttl', 'agama', 'pendidikan', 'pekerjaan', 'organisasi', 
                  'kotaLahir', 'usia', 'pendidikan_terakhir', 'is_kader', 'is_dewan', 
                  'usia_kategori', 'rank_partai', 'partai']
        self.df = pd.DataFrame(columns=columns)
    
    def extract_education(self, edu_text):
        """Extract clean education info from long text"""
        if not edu_text or edu_text.strip() == '':
            return 'Tidak tersedia'
        
        # Look for highest education level mentioned
        edu_levels = ['S3', 'S2', 'S1', 'DIPLOMA', 'SMA', 'SMP', 'SD']
        edu_text_upper = str(edu_text).upper()
        
        for level in edu_levels:
            if level in edu_text_upper:
                # Try to extract institution name after the level
                pattern = rf'{level}[,\s]*([^.]+)'
                match = re.search(pattern, edu_text_upper)
                if match:
                    institution = match.group(1).strip()
                    return f"{level} - {institution}"
                return level
        
        return str(edu_text)[:100] + '...' if len(str(edu_text)) > 100 else str(edu_text)
    
    def extract_organizations(self, org_text):
        """Extract clean organization info"""
        if not org_text or org_text.strip() == '':
            return 'Tidak tersedia'
        
        # Split by common separators and take first few organizations
        orgs = re.split(r'[,\d]+\.', str(org_text))
        clean_orgs = []
        
        for org in orgs[:3]:  # Take first 3 organizations
            org = org.strip()
            if org and len(org) > 5:  # Filter out very short/meaningless entries
                # Remove "Sebagai:" and year info
                org = re.sub(r'Sebagai:.*?Tahun:.*?\d{4}.*?-.*?\d{0,4}', '', org)
                org = org.strip()
                if org:
                    clean_orgs.append(org)
        
        return ', '.join(clean_orgs) if clean_orgs else str(org_text)[:100]
    
    def extract_birth_city(self, ttl):
        """Extract birth city from TTL field"""
        if not ttl or ttl.strip() == '':
            return 'Tidak tersedia'
        
        # TTL format is usually "City / Date"
        if '/' in str(ttl):
            city = str(ttl).split('/')[0].strip()
            return city if city else 'Tidak tersedia'
        
        return str(ttl)
    
    def calculate_age(self, ttl):
        """Calculate age from TTL field"""
        if not ttl or ttl.strip() == '':
            return None
        
        try:
            # Extract date part after "/"
            if '/' in str(ttl):
                date_part = str(ttl).split('/')[-1].strip()
                
                # Try to parse various date formats
                date_formats = ['%d %B %Y', '%d %b %Y', '%d-%m-%Y', '%d/%m/%Y']
                
                for fmt in date_formats:
                    try:
                        birth_date = datetime.strptime(date_part, fmt)
                        age = datetime.now().year - birth_date.year
                        return age if age > 0 and age < 100 else None
                    except:
                        continue
        except:
            pass
        
        return None
    
    def search_by_name(self, name_query):
        """Search members by name with improved matching"""
        if self.df.empty or not name_query:
            return []
        
        name_query = name_query.strip().lower()
        
        # Create search masks for different fields
        masks = []
        
        # Search in name field
        if 'nama' in self.df.columns:
            nama_mask = self.df['nama'].astype(str).str.lower().str.contains(name_query, na=False, regex=False)
            masks.append(nama_mask)
        
        # Search in faction
        if 'fraksi' in self.df.columns:
            fraksi_mask = self.df['fraksi'].astype(str).str.lower().str.contains(name_query, na=False, regex=False)
            masks.append(fraksi_mask)
        
        # Search in electoral district
        if 'dapil' in self.df.columns:
            dapil_mask = self.df['dapil'].astype(str).str.lower().str.contains(name_query, na=False, regex=False)
            masks.append(dapil_mask)
        
        # Search in party
        if 'partai' in self.df.columns:
            partai_mask = self.df['partai'].astype(str).str.lower().str.contains(name_query, na=False, regex=False)
            masks.append(partai_mask)
        
        # Combine all masks
        if masks:
            combined_mask = masks[0]
            for mask in masks[1:]:
                combined_mask = combined_mask | mask
            
            results = self.df[combined_mask]
        else:
            results = pd.DataFrame()
        
        # Sort by name
        if not results.empty and 'nama' in results.columns:
            results = results.sort_values('nama')
        
        # Limit results to prevent performance issues
        results = results.head(50)
        
        # Convert to records and clean up
        records = results.to_dict('records')
        return [self.clean_member_record(record) for record in records]
    
    def clean_member_record(self, record):
        """Clean up a member record for display"""
        # Clean up the education field
        if 'pendidikan' in record and record['pendidikan']:
            record['pendidikan_clean'] = self.extract_education(record['pendidikan'])
        else:
            record['pendidikan_clean'] = 'Tidak tersedia'
        
        # Clean up organization field
        if 'organisasi' in record and record['organisasi']:
            record['organisasi_clean'] = self.extract_organizations(record['organisasi'])
        else:
            record['organisasi_clean'] = 'Tidak tersedia'
        
        # Ensure kotaLahir is available
        if 'kotaLahir' not in record or not record['kotaLahir']:
            if 'ttl' in record:
                record['kotaLahir'] = self.extract_birth_city(record['ttl'])
            else:
                record['kotaLahir'] = 'Tidak tersedia'
        
        # Ensure age is calculated
        if 'usia' not in record or not record['usia']:
            if 'ttl' in record:
                record['usia'] = self.calculate_age(record['ttl'])
        
        # Clean AKD field (remove brackets and quotes)
        if 'akd_clean' in record and record['akd_clean']:
            akd = str(record['akd_clean'])
            akd = re.sub(r'[\[\]\'""]', '', akd)
            akd = akd.replace(',', ', ')
            record['akd_clean'] = akd
        
        # Ensure required fields have default values
        required_fields = {
            'nama': 'Nama tidak tersedia',
            'fraksi': 'Fraksi tidak tersedia',
            'dapil': 'Dapil tidak tersedia',
            'akd_clean': 'Tidak tersedia',
            'ttl': 'Tidak tersedia',
            'agama': 'Tidak tersedia',
            'kotaLahir': 'Tidak tersedia',
            'usia_kategori': 'Tidak tersedia',
            'is_kader': '0',
            'is_dewan': '0'
        }
        
        for field, default in required_fields.items():
            if field not in record or not record[field]:
                record[field] = default
        
        return record
    
    def get_all_members(self, limit=9):
        """Get all members with pagination"""
        if self.df.empty:
            return []
        
        records = self.df.head(limit).to_dict('records')
        return [self.clean_member_record(record) for record in records]
    
    def get_member_by_id(self, member_id):
        """Get specific member by ID"""
        if self.df.empty:
            return None
        
        try:
            member_id = int(member_id)
            if 'Anggota' in self.df.columns:
                result = self.df[self.df['Anggota'] == member_id]
                if not result.empty:
                    record = result.iloc[0].to_dict()
                    return self.clean_member_record(record)
        except Exception as e:
            print(f"Error getting member by ID: {e}")
        
        return None

# Initialize the search engine with the correct filename
dpr_search = DPRMemberSearch('dpr_data_clean.csv')

@app.route('/')
def index():
    """Main page"""
    # Since we're not using templates, return the HTML directly
    try:
        with open('templates/index.html', 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        return '''
        <!DOCTYPE html>
        <html>
        <head><title>DPR Portal</title></head>
        <body>
            <h1>DPR Portal</h1>
            <p>HTML file not found. Please ensure index.html is in the same directory.</p>
        </body>
        </html>
        '''

@app.route('/search', methods=['POST'])
def search():
    """Handle search requests"""
    try:
        data = request.get_json()
        query = data.get('query', '').strip()
        
        if not query:
            return jsonify({'error': 'Silakan masukkan kata kunci pencarian'})
        
        results = dpr_search.search_by_name(query)
        
        return jsonify({
            'results': results,
            'count': len(results),
            'query': query,
            'success': True
        })
    
    except Exception as e:
        print(f"Search error: {e}")
        return jsonify({'error': f'Terjadi kesalahan: {str(e)}'})

@app.route('/member/<int:member_id>')
def member_detail(member_id):
    """Get detailed member information"""
    try:
        member = dpr_search.get_member_by_id(member_id)
        if member:
            return jsonify(member)
        else:
            return jsonify({'error': 'Anggota tidak ditemukan'}), 404
    except Exception as e:
        print(f"Member detail error: {e}")
        return jsonify({'error': f'Terjadi kesalahan: {str(e)}'}), 500

@app.route('/api/all')
def get_all():
    """Get all members (limited)"""
    try:
        members = dpr_search.get_all_members(9)
        return jsonify({
            'members': members, 
            'count': len(members),
            'success': True
        })
    except Exception as e:
        print(f"Get all error: {e}")
        return jsonify({'error': f'Terjadi kesalahan: {str(e)}'})

@app.route('/debug')
def debug_info():
    """Debug endpoint to check data structure"""
    try:
        if dpr_search.df.empty:
            return jsonify({
                'error': 'No data loaded',
                'file_exists': os.path.exists('dpr_data.csv'),
                'current_directory': os.getcwd(),
                'files_in_directory': os.listdir('.')
            })
        
        # Get sample of actual data
        sample_data = dpr_search.df.head(3).to_dict('records')
        cleaned_sample = [dpr_search.clean_member_record(record) for record in sample_data]
        
        return jsonify({
            'total_rows': len(dpr_search.df),
            'columns': list(dpr_search.df.columns),
            'sample_data': cleaned_sample,
            'column_info': {col: str(dpr_search.df[col].dtype) for col in dpr_search.df.columns},
            'data_summary': {
                'has_nama': 'nama' in dpr_search.df.columns,
                'has_fraksi': 'fraksi' in dpr_search.df.columns,
                'has_photos': sum(1 for x in dpr_search.df.get('link_foto', []) if x),
                'valid_ids': sum(1 for x in dpr_search.df.get('Anggota', []) if pd.notnull(x))
            }
        })
    except Exception as e:
        return jsonify({'error': f'Debug error: {str(e)}'})

@app.route('/stats')
def get_stats():
    """Get data statistics"""
    try:
        if dpr_search.df.empty:
            return jsonify({'error': 'No data loaded'})
        
        stats = {
            'total_members': len(dpr_search.df),
            'with_photos': sum(1 for x in dpr_search.df.get('link_foto', []) if x and str(x).strip()),
            'fraksi_count': {},
            'dapil_count': 0,
            'agama_count': {}
        }
        
        # Safe value counts
        if 'fraksi' in dpr_search.df.columns:
            fraksi_counts = dpr_search.df['fraksi'].value_counts()
            stats['fraksi_count'] = fraksi_counts.head(10).to_dict()
        
        if 'dapil' in dpr_search.df.columns:
            stats['dapil_count'] = len(dpr_search.df['dapil'].unique())
        
        if 'agama' in dpr_search.df.columns:
            agama_counts = dpr_search.df['agama'].value_counts()
            stats['agama_count'] = agama_counts.head(10).to_dict()
        
        return jsonify(stats)
    
    except Exception as e:
        return jsonify({'error': f'Stats error: {str(e)}'})

if __name__ == '__main__':
    print("Starting DPR Portal...")
    print(f"Working directory: {os.getcwd()}")
    print(f"CSV file exists: {os.path.exists('dpr_data_ai.csv')}")
    
    app.run(debug=True, host='0.0.0.0', port=5000)