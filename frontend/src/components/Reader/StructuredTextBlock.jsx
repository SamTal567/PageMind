import { Fragment } from 'react'

import { applyHighlights } from '../../hooks/useHighlights'
import { buildNestedListTree } from '../../utils/readerContent'
import AnnotatedParagraph from './AnnotatedParagraph'
import styles from './StructuredTextBlock.module.css'

function SemanticList({ items, annotationProps, highlights }) {
  const renderList = (list, path) => {
    const ListElement = list.kind === 'ordered' ? 'ol' : 'ul'
    return (
      <ListElement className={styles.list} key={path}>
        {list.items.map(({ value, children }, itemIndex) => (
          <li
            className={styles.listItem}
            value={list.kind === 'ordered' && /^\d+\.$/.test(value.marker) ? parseInt(value.marker, 10) : undefined}
            data-list-marker={value.marker}
            key={`${value.para_hash}:${value.index ?? itemIndex}`}
          >
            <AnnotatedParagraph
              {...annotationProps(value)}
              passageText={value.text}
            >
              <span className={styles.listItemText}>{applyHighlights(value.text, highlights)}</span>
            </AnnotatedParagraph>
            {children.map((child, childIndex) => renderList(child, `${path}:${itemIndex}:${childIndex}`))}
          </li>
        ))}
      </ListElement>
    )
  }

  return buildNestedListTree(items).map((list, index) => renderList(list, `list:${index}`))
}

export default function StructuredTextBlock({
  block,
  highlights,
  annotationMap = {},
  bookId,
  chapterId,
  onAnnotationSaved,
}) {
  const annotationProps = (unit) => ({
    paraHash: unit.para_hash,
    paraIndex: unit.index,
    bookId,
    chapterId,
    annotation: annotationMap[unit.para_hash],
    onAnnotationSaved,
  })

  switch (block.type) {
    case 'heading': {
      const Heading = block.level === 3 ? 'h3' : 'h2'
      return (
        <Heading className={styles.heading} data-reading-anchor data-para-index={block.index} data-para-hash={block.para_hash}>
          {applyHighlights(block.text, highlights)}
        </Heading>
      )
    }
    case 'paragraph':
      return (
        <AnnotatedParagraph {...annotationProps(block)} passageText={block.text}>
          <p className={styles.paragraph}>{applyHighlights(block.text, highlights)}</p>
        </AnnotatedParagraph>
      )
    case 'list':
      return (
        <div className={styles.listGroup}>
          <SemanticList items={block.items} annotationProps={annotationProps} highlights={highlights} />
        </div>
      )
    case 'definition':
      return (
        <dl className={styles.definition}>
          <dt className={block.label ? styles.definitionTerm : styles.visuallyHidden}>
            {block.label || 'Definition'}
          </dt>
          <dd className={styles.definitionDescription}>
            <AnnotatedParagraph {...annotationProps(block)} passageText={block.text}>
              <p>{applyHighlights(block.text, highlights)}</p>
            </AnnotatedParagraph>
          </dd>
        </dl>
      )
    case 'quote':
      return (
        <AnnotatedParagraph {...annotationProps(block)} passageText={block.text}>
          <blockquote className={styles.quote}>{applyHighlights(block.text, highlights)}</blockquote>
        </AnnotatedParagraph>
      )
    case 'code':
      return (
        <AnnotatedParagraph {...annotationProps(block)} passageText={block.text}>
          <pre className={styles.code}><code>{applyHighlights(block.text, highlights)}</code></pre>
        </AnnotatedParagraph>
      )
    case 'scene_break':
      return <hr className={styles.sceneBreak} aria-label="Scene break" />
    default:
      return <Fragment />
  }
}
