"""HTMX response helpers implementing the mandatory response contract."""
from flask import request, render_template, make_response


def is_htmx_request():
    return request.headers.get('HX-Request') == 'true'


def render_page_or_partial(full_template, partial_template, **context):
    """Render full page for normal requests, partial for HTMX."""
    if is_htmx_request():
        return render_template(partial_template, **context)
    return render_template(full_template, **context)


def htmx_redirect(url):
    """Trigger a client-side redirect from an HTMX response."""
    resp = make_response('', 200)
    resp.headers['HX-Redirect'] = url
    return resp


def validation_error_response(errors, template='components/_validation_errors.html'):
    """Return 422 with inline validation errors fragment."""
    return render_template(template, errors=errors), 422


def conflict_response(message, existing=None):
    """Return 409 with conflict warning modal."""
    resp = make_response(
        render_template('components/_conflict_modal.html',
                        message=message, existing=existing),
        409
    )
    resp.headers['HX-Retarget'] = '#modal-container'
    resp.headers['HX-Reswap'] = 'innerHTML'
    return resp


def forbidden_response(reason='You do not have permission to perform this action.'):
    """Return 403 with forbidden message fragment."""
    return render_template('components/_forbidden.html', reason=reason), 403


def success_banner(message, target='#flash-container'):
    """Return success banner fragment with OOB swap."""
    html = render_template('components/_flash.html',
                           messages=[{'category': 'success', 'text': message}])
    return f'<div id="flash-container" hx-swap-oob="true">{html}</div>'
