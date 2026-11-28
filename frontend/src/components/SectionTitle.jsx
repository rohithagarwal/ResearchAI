export default function SectionTitle({ title, description, action, icon: Icon }) {
  return (
    <div className="section-title-row">
      <div className="section-title-main">
        {Icon && <span className="section-icon"><Icon size={15} /></span>}
        <div><h2>{title}</h2>{description && <p>{description}</p>}</div>
      </div>
      {action && <div className="section-action">{action}</div>}
    </div>
  )
}
