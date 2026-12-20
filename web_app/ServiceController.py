import os
from pystemd.systemd1 import Unit
from pystemd.systemd1 import Manager

class ServiceController(object):
    """
        A simple wrapper around pystemd to manage systemd services
    """
    
    manager = Manager(_autoload=True)

    def __init__(self, unit):
        """
            param: unit: a systemd unit name (ie str2str_tcp.service...)
        """
        self.unit = Unit(bytes(unit, 'utf-8'), _autoload=True)
        
    def update_status(self, service):
        """Share one connection for this poll only. Always read fresh values."""
        with self.unit.bus_context() as bus:
            service["active"] = self.isActive(bus)
            service["status"] = self.status(bus)
            service["result"] = self.get_result(bus)

    def _read_string(self, interface, name, bus):
        if bus is None:
            return getattr(interface, name)
        # Normal pystemd property access opens a new connection for each read.
        return bus.get_property(self.unit.destination, self.unit.path,
                                interface.interface_name, name.encode(), b's')

    def isActive(self, bus=None):
        state = self._read_string(self.unit.Unit, 'ActiveState', bus)
        return state in (b'active', b'activating')

    def get_nrestart(self):
        """
            Get the number of restarts since the last service startup
        """
        return self.unit.Service.NRestarts

    def get_result(self, bus=None):
        """
            Get the unit return status.
            success => it's ok
            exit-code => str2str doesn't start successfully
            We can read a success between the startup and the first error
        """
        if "org.freedesktop.systemd1.Service" in self.unit._interfaces:
            return self._read_string(self.unit.Service, 'Result', bus).decode()
        elif "org.freedesktop.systemd1.Timer" in self.unit._interfaces:
            return self._read_string(self.unit.Timer, 'Result', bus).decode()

    def getUser(self):
        return self.unit.Service.User.decode()
    
    def status(self, bus=None):
        """
            get the unit status:
            auto-restart: the service will restart later
            start: the service is starting
            running; the service is running
        """
        return self._read_string(self.unit.Unit, 'SubState', bus).decode()

    def start(self):
        """
            Start the unit.
            It will reset the failed counter before starting the unit.
        """
        try:
            self.manager.Manager.ResetFailedUnit(self.unit.Unit.Names[0])
        except:
            pass
        self.manager.Manager.EnableUnitFiles(self.unit.Unit.Names, False, True)
        return self.unit.Unit.Start(b'replace')
        
    def stop(self):
        """
            Stop the unit.
        """
        self.manager.Manager.DisableUnitFiles(self.unit.Unit.Names, False)
        return self.unit.Unit.Stop(b'replace')
        
    def restart(self):
        """
            Restart the unit.
        """
        return self.unit.Unit.Restart(b'replace')