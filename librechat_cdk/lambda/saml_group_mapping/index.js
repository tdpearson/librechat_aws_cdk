exports.handler = async (event) => {
    const groupMapping = require('./group_mapping.json');
    const samlGroupsRaw = event.request.userAttributes['custom:saml_groups'] || '';
    
    // SAML groups often come as a comma-separated list or a semicolon-separated list of DNs
    // Example: "cn=admins,ou=groups,dc=example,dc_com;cn=users,ou=groups,dc=example,dc_com"
    const samlGroups = samlGroupsRaw.split(/[;,\s]+/).filter(Boolean);
    
    const assignedGroups = [];
    for (const groupDn of samlGroups) {
        // Try to find a match in the mapping. 
        // Supports exact DN match or just the CN part.
        for (const [pattern, cognitoGroup] of Object.entries(groupMapping)) {
            if (groupDn === pattern || (groupDn.startsWith('cn=') && groupDn.split(',')[0].substring(3) === pattern)) {
                if (!assignedGroups.includes(cognitoGroup)) {
                    assignedGroups.push(cognitoGroup);
                }
            }
        }
    }
    
    // Cognito expects groups in the 'cognito:groups' claim
    event.response.claims['cognito:groups'] = assignedGroups;
    
    return event;
};
