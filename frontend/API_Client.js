export async function getAnalyse(text) {
    let result = null;
    // URL anpassen falls nötig (z.B. http://localhost:8000/api/getAnalyse)
    // Bei nginx-Proxy im Docker-Verbund bleibt es /api/...
    const apiUrl = "/api/getAnalyse"; 
    
    try {
        const response = await fetch(apiUrl, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ text: text })
        });
        
        if (!response.ok) {
            throw new Error(`HTTP Fehler! Status: ${response.status}`);
        }
        
        result = await response.json();
    } catch (err) {
        console.error("Fehler beim Abrufen der Analyse:", err);
        throw err;
    }
    return result;
}
