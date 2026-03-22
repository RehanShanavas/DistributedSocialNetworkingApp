def create_author_fqid(request, author):
    return str(request.get_host()) + f"/api/authors/{author.serial}/"
