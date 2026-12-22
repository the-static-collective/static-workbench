import click


def describe(click):
    return click.option("--preview", is_flag=True)
