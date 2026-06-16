import os

template_dir = r"c:\Users\Waqas warsi\Desktop\Co-Rider-App\templates"

pwa_code = """
    <!-- PWA Setup -->
    <link rel="manifest" href="{{ url_for('static', filename='manifest.json') }}">
    <script>
      if ('serviceWorker' in navigator) {
        window.addEventListener('load', () => {
          navigator.serviceWorker.register('/static/service-worker.js').then(registration => {
            console.log('SW registered: ', registration);
          }).catch(registrationError => {
            console.log('SW registration failed: ', registrationError);
          });
        });
      }
    </script>
</head>
"""

for file in os.listdir(template_dir):
    if file.endswith(".html"):
        filepath = os.path.join(template_dir, file)
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
        
        if '<link rel="manifest"' not in content and '</head>' in content:
            new_content = content.replace("</head>", pwa_code)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(new_content)
            print(f"Updated {file}")
