def create_author_fqid(request, author) -> str:
    scheme = "https" if request.is_secure() else "http"
    host = request.get_host()
    return f"{scheme}://{host}/api/authors/{author.serial}/"