async function getAnalyse(text) {
    let result = ""
    try {
        const response = await fetch("http://localhost:8000/api/getAnalyse", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({text: text, test : "Hallo Welt"})
        })
        if (!response.ok) throw new Error(`HTTP ${response.status}`)
        result = await response.json()
    } catch (err) {
        console.log("Fehler", err)
    }
    return result
}
const data = await getAnalyse("Hallo Welt!")
console.log(data)