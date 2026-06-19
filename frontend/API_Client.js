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

export async function getAnalyseFile(file) {
    let result = null;
    const apiUrl = "/api/uploadFile";

    const formData = new FormData();
    formData.append("file", file);

    try {
        const response = await fetch(apiUrl, {
            method: "POST",
            body: formData   // Content-Type wird vom Browser inkl. boundary gesetzt
        });

        if (!response.ok) {
            // FastAPI liefert Fehler als { detail: "..." }
            let msg = `HTTP Fehler! Status: ${response.status}`;
            try {
                const errBody = await response.json();
                if (errBody && errBody.detail) msg = errBody.detail;
            } catch (_) { /* kein JSON-Body */ }
            throw new Error(msg);
        }

        result = await response.json();
    } catch (err) {
        console.error("Fehler beim Hochladen der Datei:", err);
        throw err;
    }
    return result;
}
