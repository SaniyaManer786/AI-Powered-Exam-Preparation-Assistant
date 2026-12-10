import { useEffect, useState } from 'react'
import { getAnswerAsset } from '../../app/answerApi'

export default function ReferenceImage({ itemId, assetIndex, asset, hideSourceMeta = false }) {
  const [url, setUrl] = useState('')
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let active = true
    let objectUrl = ''
    setUrl('')
    setFailed(false)
    getAnswerAsset(itemId, assetIndex)
      .then((blob) => {
        if (!active) return
        objectUrl = URL.createObjectURL(blob)
        setUrl(objectUrl)
      })
      .catch(() => {
        if (active) setFailed(true)
      })
    return () => {
      active = false
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [assetIndex, itemId])

  if (failed) {
    return (
      <p className="notice-text">
        {hideSourceMeta ? 'Image could not be loaded.' : 'Reference image metadata is available but the local image could not be loaded.'}
      </p>
    )
  }

  if (!url) {
    return <p className="notice-text">{hideSourceMeta ? 'Loading image...' : 'Loading reference image...'}</p>
  }

  return (
    <figure style={{ margin: '10px 0 0' }}>
      <img
        src={url}
        alt={hideSourceMeta ? 'Answer image' : `Reference figure from page ${asset.pageNumber ?? 'unknown'}`}
        style={{ maxWidth: '100%', borderRadius: 8, border: '1px solid #ddd4eb' }}
      />
      {!hideSourceMeta && (
        <figcaption style={{ fontSize: 11, color: 'var(--color-muted)', marginTop: 5 }}>
          Source reference image from page {asset.pageNumber ?? 'unknown'}. This is not a generated diagram.
        </figcaption>
      )}
    </figure>
  )
}
