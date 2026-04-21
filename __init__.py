def classFactory(iface):
    from .por import PorPlugin
    return PorPlugin(iface)