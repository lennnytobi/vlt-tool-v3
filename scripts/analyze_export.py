import pandas as pd
import os
import sys

# Config
CSV_FILE = os.path.join(os.path.dirname(__file__), "leads_export.csv")

def analyze_csv():
    if not os.path.exists(CSV_FILE):
        print(f"Error: {CSV_FILE} not found. Please run export_to_csv.py first.")
        return

    print(f"Loading {CSV_FILE}...")
    try:
        df = pd.read_csv(CSV_FILE)
    except Exception as e:
        print(f"Failed to read CSV: {e}")
        return

    total_rows = len(df)
    print(f"\n{'='*40}")
    print(f" DATA QUALITY REPORT")
    print(f" Total Leads: {total_rows}")
    print(f"{'='*40}")

    if total_rows == 0:
        print("No data to analyze.")
        return

    # --- 1. Contact Coverage ---
    print(f"\n--- Contact Information Coverage ---")
    
    def get_coverage(col):
        if col not in df.columns: return 0, 0.0
        # Count non-null and non-empty strings
        count = df[col].replace('', float('nan')).count()
        return count, (count / total_rows) * 100

    phone_count, phone_pct = get_coverage('phone')
    website_count, website_pct = get_coverage('website')
    email_count, email_pct = get_coverage('email')
    industry_count, industry_pct = get_coverage('industry')
    
    print(f"Phone Numbers: {phone_count} ({phone_pct:.1f}%)")
    print(f"Websites:      {website_count} ({website_pct:.1f}%)")
    print(f"Emails:        {email_count} ({email_pct:.1f}%)")
    print(f"Industry Tags: {industry_count} ({industry_pct:.1f}%)")

    # --- 2. Roof Size Stats ---
    print(f"\n--- Roof Size Statistics ---")
    if 'roof_size_m2' in df.columns:
        # Convert to numeric, errors to NaN
        roofs = pd.to_numeric(df['roof_size_m2'], errors='coerce')
        valid_roofs = roofs.dropna()
        valid_count = len(valid_roofs)
        coverage_pct = (valid_count / total_rows) * 100
        
        print(f"Leads with Roof Size: {valid_count} ({coverage_pct:.1f}%)")
        
        if valid_count > 0:
            print(f"Average Size: {valid_roofs.mean():.1f} m²")
            print(f"Median Size:  {valid_roofs.median():.1f} m²")
            print(f"Min / Max:    {valid_roofs.min():.1f} m² / {valid_roofs.max():.1f} m²")
    else:
        print("Column 'roof_size_m2' not found.")

    # --- 3. Industry Distribution ---
    print(f"\n--- Top Industries ---")
    if 'industry' in df.columns:
        top_industries = df['industry'].dropna().value_counts().head(10)
        for ind, count in top_industries.items():
            print(f"  {ind:<20}: {count}")
    else:
        print("Column 'industry' not found.")

    # --- 4. Quality Score ---
    print(f"\n--- Quality Scores ---")
    if 'score' in df.columns:
        scores = pd.to_numeric(df['score'], errors='coerce').dropna()
        if len(scores) > 0:
            print(f"Average Score: {scores.mean():.1f}")
            
    # Generate HTML Report
    generate_html_report(df)

def generate_html_report(df):
    html_file = os.path.join(os.path.dirname(__file__), "analysis_report.html")
    
    total_leads = len(df)
    
    # --- 1. Roof Dist (Revised Buckets) ---
    roof_counts = []
    roof_labels = ['0-600m²', '600-1000m²', '1000-2000m²', '2000-15000m²', '15000-35000m²', '>35000m²']
    if 'roof_size_m2' in df.columns:
        valid_roofs = pd.to_numeric(df['roof_size_m2'], errors='coerce').dropna()
        # Bins: 0-600, 600-1000, 1000-2000, 2000-15000, 15000-35000, 35000+
        bins = [0, 600, 1000, 2000, 15000, 35000, float('inf')]
        dist = pd.cut(valid_roofs, bins=bins, labels=roof_labels, right=False).value_counts().sort_index()
        roof_counts = dist.tolist()
    
    # --- 2. Industries ---
    ind_labels = []
    ind_data = []
    if 'industry' in df.columns:
        top_ind = df['industry'].dropna().value_counts().head(10)
        ind_labels = top_ind.index.tolist()
        ind_data = top_ind.tolist()

    # --- 3. Quality Score Histogram (0-100, step 10) ---
    score_labels = [f"{i}-{i+10}" for i in range(0, 100, 10)]
    score_counts = [0] * 10
    if 'score' in df.columns:
        scores = pd.to_numeric(df['score'], errors='coerce').dropna()
        # Iterate to fill bins safely
        for s in scores:
            if pd.isna(s): continue
            idx = int(s // 10)
            if idx >= 10: idx = 9 # Cap 100 at the last bin (90-100)
            if idx < 0: idx = 0
            score_counts[idx] += 1
            
    # --- 4. Coverage Stats ---
    def get_pct(col):
        if col not in df.columns: return 0
        return (df[col].replace('', float('nan')).count() / total_leads) * 100

    phone_pct = get_pct('phone')
    web_pct = get_pct('website')
    ind_pct = get_pct('industry')

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Lead Data Analysis</title>
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <style>
            body {{ font-family: 'Segoe UI', sans-serif; padding: 20px; background: #f4f6f8; color: #333; }}
            .container {{ max_width: 1000px; margin: 0 auto; background: white; padding: 30px; border-radius: 12px; box-shadow: 0 4px 15px rgba(0,0,0,0.05); }}
            h1 {{ text-align: center; margin-bottom: 40px; color: #2c3e50; }}
            h2 {{ margin-top: 50px; margin-bottom: 20px; font-size: 1.2rem; border-bottom: 2px solid #eee; padding-bottom: 10px; }}
            
            .coverage-section {{ margin-bottom: 40px; }}
            .coverage-row {{ display: flex; align-items: center; margin-bottom: 15px; }}
            .cv-label {{ width: 150px; font-weight: 600; }}
            .cv-bar-bg {{ flex-grow: 1; background: #e9ecef; height: 24px; border-radius: 12px; overflow: hidden; }}
            .cv-bar-fill {{ height: 100%; background: linear-gradient(90deg, #4facfe 0%, #00f2fe 100%); line-height: 24px; text-align: right; color: white; padding-right: 10px; font-size: 12px; font-weight: bold; transition: width 1s ease-in-out; }}
            .cv-val {{ width: 60px; text-align: right; margin-left: 10px; font-weight: bold; }}

            .charts-grid {{ display: grid; grid-template-columns: 1fr; gap: 40px; }}
            canvas {{ max-height: 350px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>Lead Data Analysis Report</h1>
            <p style="text-align: center; font-size: 1.1em;">Total Leads Parsed: <strong>{total_leads}</strong></p>
            
            <div class="coverage-section">
                <h2>Data Coverage</h2>
                
                <div class="coverage-row">
                    <div class="cv-label">Phone Numbers</div>
                    <div class="cv-bar-bg">
                        <div class="cv-bar-fill" style="width: {phone_pct:.1f}%; background: #36a2eb;">{phone_pct:.1f}%</div>
                    </div>
                </div>
                
                <div class="coverage-row">
                    <div class="cv-label">Websites</div>
                    <div class="cv-bar-bg">
                        <div class="cv-bar-fill" style="width: {web_pct:.1f}%; background: #ff6384;">{web_pct:.1f}%</div>
                    </div>
                </div>
                
                <div class="coverage-row">
                    <div class="cv-label">Industry Tags</div>
                    <div class="cv-bar-bg">
                        <div class="cv-bar-fill" style="width: {ind_pct:.1f}%; background: #4bc0c0;">{ind_pct:.1f}%</div>
                    </div>
                </div>
            </div>

            <div class="charts-grid">
                <div>
                    <h2>Roof Size Distribution</h2>
                    <p style="font-size: 0.9em; color: #666;">Distrubution based on roof area in m²</p>
                    <canvas id="roofChart"></canvas>
                </div>
                
                <div>
                    <h2>Quality Score Histogram</h2>
                     <p style="font-size: 0.9em; color: #666;">Frequency of leads per score range (0-100)</p>
                    <canvas id="scoreChart"></canvas>
                </div>

                <div>
                    <h2>Top 10 Industries</h2>
                    <canvas id="indChart"></canvas>
                </div>
            </div>
        </div>

        <script>
            // Roof Chart
            new Chart(document.getElementById('roofChart'), {{
                type: 'bar',
                data: {{
                    labels: {roof_labels},
                    datasets: [{{
                        label: 'Number of Buildings',
                        data: {roof_counts},
                        backgroundColor: '#36a2eb',
                        borderRadius: 4
                    }}]
                }},
                options: {{ responsive: true, plugins: {{ legend: {{ display: false }} }} }}
            }});

            // Score Chart (Histogram)
            new Chart(document.getElementById('scoreChart'), {{
                type: 'bar',
                data: {{
                    labels: {score_labels},
                    datasets: [{{
                        label: 'Leads count',
                        data: {score_counts},
                        backgroundColor: '#ffcd56',
                        borderRadius: 4
                    }}]
                }},
                options: {{ responsive: true, plugins: {{ legend: {{ display: false }} }} }}
            }});
            
            // Industry Chart
            new Chart(document.getElementById('indChart'), {{
                type: 'bar',
                data: {{
                    labels: {ind_labels},
                    datasets: [{{
                        label: 'Count',
                        data: {ind_data},
                        backgroundColor: '#4bc0c0',
                        borderRadius: 4
                    }}]
                }},
                options: {{ indexAxis: 'y', responsive: true, plugins: {{ legend: {{ display: false }} }} }}
            }});
        </script>
    </body>
    </html>
    """
    
    with open(html_file, "w", encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"\n[Visual Report Generated] -> {html_file}")
    try:
        os.startfile(html_file) 
    except:
        pass

if __name__ == '__main__':
    analyze_csv()
