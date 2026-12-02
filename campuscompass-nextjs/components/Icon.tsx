export default function Icon({ name, className = 'icon' }: { name: string; className?: string }) {
  return <svg aria-hidden="true" className={className}><use href={`/icons.svg#i-${name}`} /></svg>;
}
