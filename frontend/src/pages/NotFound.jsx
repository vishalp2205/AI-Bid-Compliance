import { Link } from 'react-router-dom'

export default function NotFound() {
  return (
    <div className="container-gov py-16">
      <h1 className="mb-2 text-2xl font-semibold text-gov-navy">Page not found</h1>
      <p className="mb-5 text-gov-grey">
        The address you followed does not exist on this portal.
      </p>
      <Link to="/" className="btn-primary">Return to the home page</Link>
    </div>
  )
}
