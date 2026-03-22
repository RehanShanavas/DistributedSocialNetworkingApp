def create_author_fqid(request, author):
    return str(request.get_host()) + "api/authors/" + author.serial + "/"
