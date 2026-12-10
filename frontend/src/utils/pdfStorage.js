const DB_NAME = 'examprep-pdf'
const STORE_NAME = 'generated'
const DB_VERSION = 1

let dbPromise = null

function openDatabase() {
  if (typeof window === 'undefined' || !window.indexedDB) {
    return Promise.reject(new Error('IndexedDB is not available.'))
  }
  if (!dbPromise) {
    dbPromise = new Promise((resolve, reject) => {
      const request = window.indexedDB.open(DB_NAME, DB_VERSION)
      request.onupgradeneeded = () => {
        if (!request.result.objectStoreNames.contains(STORE_NAME)) {
          request.result.createObjectStore(STORE_NAME)
        }
      }
      request.onsuccess = () => resolve(request.result)
      request.onerror = () => reject(request.error || new Error('Could not open PDF storage.'))
    })
  }
  return dbPromise
}

export function buildPdfStorageKey(userId, academic = {}) {
  const parts = [
    userId || 'guest',
    academic.branchId,
    academic.year,
    academic.pattern,
    academic.semester,
    academic.subject,
  ]
  return parts.map((value) => String(value ?? '').trim()).join('|')
}

export async function savePdfBlob(key, blob) {
  if (!key || !blob) return
  const db = await openDatabase()
  await new Promise((resolve, reject) => {
    const transaction = db.transaction(STORE_NAME, 'readwrite')
    const store = transaction.objectStore(STORE_NAME)
    store.clear()
    store.put(blob, key)
    transaction.oncomplete = () => resolve()
    transaction.onerror = () => reject(transaction.error || new Error('Could not save the PDF.'))
    transaction.onabort = () => reject(transaction.error || new Error('Could not save the PDF.'))
  })
}

export async function loadPdfBlob(key) {
  if (!key) return null
  const db = await openDatabase()
  return new Promise((resolve, reject) => {
    const request = db.transaction(STORE_NAME, 'readonly').objectStore(STORE_NAME).get(key)
    request.onsuccess = () => resolve(request.result || null)
    request.onerror = () => reject(request.error || new Error('Could not load the PDF.'))
  })
}

export async function clearPdfBlobs() {
  if (typeof window === 'undefined' || !window.indexedDB) return
  const db = await openDatabase()
  await new Promise((resolve, reject) => {
    const transaction = db.transaction(STORE_NAME, 'readwrite')
    transaction.objectStore(STORE_NAME).clear()
    transaction.oncomplete = () => resolve()
    transaction.onerror = () => reject(transaction.error || new Error('Could not clear the PDF.'))
    transaction.onabort = () => reject(transaction.error || new Error('Could not clear the PDF.'))
  })
}
