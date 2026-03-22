def create_author_fqid(request, author):
    prefix = "http://" + str(request.get_host())
    return prefix + f"/api/authors/{author.serial}/"
